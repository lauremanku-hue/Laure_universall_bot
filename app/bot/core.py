import json
import re
import uuid

from app.bot.adapters import IncomingMessage, get_adapter
from app.extensions import db, get_redis
from app.models.user import Platform, User
from app.modules import downloader, education, entertainment, stickers
from app.services import subscription_service as subs

DiceArgs = re.compile(r"^de(?:\s+(\d+))?(?:\s+(\d+))?$")

PREMIUM_COMMANDS = ("telecharger", "audio", "sticker")


class BotCore:
    """Répartiteur central : reçoit un message normalisé, répond via l'adaptateur.

    L'état de conversation (quiz en cours, devinette posée) est stocké dans Redis
    avec une clé par utilisateur.
    """

    def __init__(self):
        self._adapters = {}

    def adapter_for(self, platform: str):
        if platform not in self._adapters:
            self._adapters[platform] = get_adapter(platform)
        return self._adapters[platform]

    def handle(self, message: IncomingMessage) -> list[str]:
        platform = Platform(message.platform)
        user = User.get_or_create(platform, message.platform_user_id, message.display_name)
        user.touch()
        db.session.commit()

        if not user.can_use_bot:
            return [subs.EXPIRED.format(days=3)]

        responses = self._route(user, message.text.strip())
        adapter = self.adapter_for(message.platform)
        for response in responses:
            adapter.send_text(user.platform_user_id, response)
        return responses

    def _route(self, user: User, text: str) -> list[str]:
        if not text:
            return ["Envoie-moi une commande, ou tape *aide*. 🙂"]

        parts = text.lower().split()
        command = parts[0].lstrip("/")

        if text.isdigit() and self._state(user).get("quiz"):
            return [self._continue_quiz(user, text)]

        if command in ("start", "menu", "aide", "help"):
            return [subs.MENU]
        if command in ("abonnement", "premium", "tarifs"):
            return [subs.abonnement_text(user)]
        if command == "statut":
            return [subs.status_text(user)]
        if command == "payer":
            return self._handle_payment(user, parts)
        if command == "quiz":
            return self._handle_quiz(user, parts)
        if command == "cours":
            return self._handle_courses(parts)
        if command == "devinette":
            return self._handle_riddle(user, parts)
        if command == "reponse":
            return [entertainment.reveal_riddle(self._state(user).get("riddle_answer"))]
        if command == "motivation":
            return [entertainment.motivation()]
        if command in ("de", "dé", "dice"):
            return self._handle_dice(parts)
        if command in PREMIUM_COMMANDS:
            return self._handle_premium_tool(user, text, parts)
        return self._handle_unknown(user)

    def _handle_unknown(self, user: User) -> list[str]:
        from app.tasks.celery_app import schedule_auto_reply

        schedule_auto_reply.delay(
            platform=user.platform.value,
            platform_user_id=user.platform_user_id,
        )
        return ["Je n'ai pas compris 🤔. Tape *aide* pour voir les commandes disponibles !"]

    def _handle_payment(self, user: User, parts: list[str]) -> list[str]:
        if parts[0] == "payerauto" and len(parts) >= 2:
            parts = ["payer", parts[1], "om"] + parts[2:]
        if len(parts) < 2:
            return [subs.abonnement_text(user)]
        period_key = parts[1]
        method = parts[2].lower() if len(parts) > 2 else "manual"
        if method in ("om", "orange", "momo", "auto"):
            return self._handle_auto_payment(user, period_key, parts[3:])
        reference = " ".join(parts[2:])
        auto_code = not reference
        if auto_code:
            reference = uuid.uuid4().hex[:6].upper()
        payment = subs.create_manual_payment(user, period_key, reference)
        if payment is None:
            return ["Formule inconnue. Formules valides : 2w, 1m, 3m, 6m, 1y, 2y."]
        from app.tasks.celery_app import notify_admin_payment

        notify_admin_payment.delay(
            user_public_id=user.public_id,
            payment_public_id=payment.public_id,
            period_key=payment.period_key,
            reference=payment.reference,
        )
        label = subs.PREMIUM_PERIODS[period_key][0]
        if auto_code:
            from flask import current_app

            from app.services.payments import OM_PRICES

            number = current_app.config.get("ADMIN_MSISDN") or "237686683246"
            return [
                subs.MANUAL_PAY_INFO.format(
                    label=label,
                    amount=OM_PRICES[period_key],
                    number=number,
                    code=reference,
                )
            ]
        return [subs.PAYMENT_CONFIRM.format(label=label)]

    def _handle_auto_payment(self, user: User, period_key: str, args: list[str]) -> list[str]:
        from app.services import payments

        phone = args[0] if args else (user.phone or "")
        payment, error = payments.initiate_auto_payment(user, period_key, phone)
        if error:
            return [error]
        label = subs.PREMIUM_PERIODS[payment.period_key][0]
        return [
            subs.OM_CONFIRM.format(
                url=payment.payment_url,
                amount=int(payment.amount),
                currency=payment.currency,
                label=label,
            )
        ]

    def _handle_quiz(self, user: User, parts: list[str]) -> list[str]:
        subject = parts[1] if len(parts) > 1 else "it"
        started = education.start_quiz(subject)
        if started is None:
            return ["Matières disponibles : `quiz it`, `quiz sciences`."]
        question, session = started
        self._state(user, quiz=session.to_state(), riddle_answer=None)
        return [question]

    def _continue_quiz(self, user: User, text: str) -> str:
        state = self._state(user)
        session = education.QuizSession.from_state(state["quiz"])
        feedback = session.answer(text)
        if session.current() is None:
            self._state(user, quiz=None)
        else:
            self._state(user, quiz=session.to_state())
        return feedback

    def _handle_courses(self, parts: list[str]) -> list[str]:
        subject = parts[1] if len(parts) > 1 else ""
        if not subject:
            return [education.list_courses("it")]
        if len(parts) > 2 and parts[2].isdigit():
            return [education.read_course(subject, int(parts[2]))]
        return [education.list_courses(subject)]

    def _handle_riddle(self, user: User, parts: list[str]) -> list[str]:
        category = parts[1] if len(parts) > 1 else ""
        message, answer = entertainment.riddle(category)
        self._state(user, riddle_answer=answer)
        return [message]

    def _handle_dice(self, parts: list[str]) -> list[str]:
        match = DiceArgs.match(" ".join(parts))
        count = int(match.group(1)) if match and match.group(1) else 1
        faces = int(match.group(2)) if match and match.group(2) else 6
        return [entertainment.roll_dice(count, faces)]

    def _handle_premium_tool(self, user: User, text: str, parts: list[str]) -> list[str]:
        if not user.is_premium:
            return [subs.gate_message(user)]
        command = parts[0]
        argument = text[len(command):].strip()
        if not argument:
            return [f"Utilisation : `{command} <texte ou lien>`."]
        if command == "sticker":
            path = stickers.create_text_sticker(argument)
            adapter = self.adapter_for(user.platform.value)
            adapter.send_file(user.platform_user_id, str(path), caption="Ton sticker 🎨")
            return ["Sticker prêt ! 🎨"]
        mode = "audio" if command == "audio" else "video"
        if not downloader.is_supported_url(argument):
            return ["Envoie un lien valide (YouTube, TikTok, etc.)."]
        path = downloader.download(argument, mode=mode)
        if path is None:
            return [
                "Téléchargement impossible (lien invalide, fichier trop lourd ou site bloqué)."
            ]
        adapter = self.adapter_for(user.platform.value)
        sent = adapter.send_file(user.platform_user_id, str(path), caption="Voilà ton fichier ✅")
        return ["Voilà ton fichier ✅" if sent else "Fichier prêt mais envoi impossible (trop lourd ?)."]

    def _state(self, user: User, **updates):
        redis = get_redis()
        key = f"conv:{user.platform.value}:{user.platform_user_id}"
        raw = redis.get(key)
        state = json.loads(raw) if raw else {}
        if updates:
            state = {**state, **{k: v for k, v in updates.items() if v is not None}}
            if state.get("quiz") is None:
                state.pop("quiz", None)
            redis.set(key, json.dumps(state, default=str))
        return state

    def send_message(self, platform: str, platform_user_id: str, text: str) -> bool:
        return self.adapter_for(platform).send_text(platform_user_id, text)
