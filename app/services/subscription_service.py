from app.extensions import db
from app.models.subscription import Payment, PaymentMethod, PaymentStatus
from app.models.user import PREMIUM_PERIODS, SubscriptionStatus, User

WELCOME = (
    "👋 Bienvenue sur *LAURE-UNIVERSEL* !\n\n"
    "Je suis ton bot assistant multi-plateforme.\n"
    "Tape *aide* pour voir tout ce que je sais faire. 🚀"
)

MENU = (
    "🤖 *LAURE-UNIVERSEL* — Commandes :\n\n"
    "📚 *Éducation*\n"
    "• `quiz it` / `quiz sciences` — démarrer un quiz\n"
    "• `cours it` / `cours sciences` — lister les cours\n"
    "• `cours it 1` — lire un cours\n\n"
    "🎉 *Divertissement*\n"
    "• `devinette` / `devinette monde` — une devinette\n"
    "• `reponse` — solution de la devinette\n"
    "• `motivation` — citation du jour\n"
    "• `de` / `de 3` — lancer les dés\n\n"
    "🛠 *Outils (Premium)*\n"
    "• `telecharger <lien>` — vidéo\n"
    "• `audio <lien>` — audio\n"
    "• `sticker <texte>` — créer un sticker\n\n"
    "💳 *Abonnement*\n"
    "• `abonnement` — tarifs et statut\n"
    "• `payer <formule> <référence>` — envoyer un paiement manuel\n"
    "• `statut` — ton statut"
)

UPGRADE = (
    "🔒 Cette option est réservée aux membres *Premium*.\n\n"
    "Tape `abonnement` pour voir les formules "
    "(de 2 semaines à 2 ans). 💳"
)

EXPIRED = (
    "⏳ Ton accès gratuit de {days} jours est terminé.\n\n"
    "Tape `abonnement` pour passer Premium et continuer à profiter du bot. 🚀"
)

OM_CONFIRM = (
    "💳 Paiement mobile de *{amount} {currency}* pour la formule "
    "*{label}*.\n\n"
    "Clique sur ce lien pour payer :\n{url}\n\n"
    "D\u00e8s que le paiement est confirm\u00e9 (lien valable ~30 min), ton Premium "
    "s'active automatiquement ici. ✅"
)

MANUAL_PAY_INFO = (
    "\U0001f4b3 Pour activer *{label}* :\n\n"
    "1. Envoie *{amount} XAF* par Orange Money au num\u00e9ro\n"
    "   *{number}*\n"
    "2. Ta r\u00e9f\u00e9rence de suivi : *{code}*\n"
    "3. L'admin valide et ton Premium s'active automatiquement ici. \u2705"
)

PAYMENT_CONFIRM = (
    "✅ Demande de paiement enregistrée (formule *{label}*).\n\n"
    "Elle sera validée par l'administrateur. Tu recevras une confirmation ici. 🙏"
)

PRICES = {
    "2w": 3.0,
    "1m": 5.0,
    "3m": 12.0,
    "6m": 20.0,
    "1y": 35.0,
    "2y": 60.0,
}

PRICE_LINES = "\n".join(
    f"• `{key}` — {label} : {price}$"
    for key, (label, _) in PREMIUM_PERIODS.items()
    for price in [PRICES[key]]
)


def abonnement_text(user: User) -> str:
    header = "💳 *Formules Premium*\n\n" + PRICE_LINES + "\n\n"
    header += "Paiement manuel : envoie `payer <formule> <ta référence>` après avoir payé à l'admin.\n"
    header += "Paiement auto Orange Money : `payer <formule> om` (ex : `payer 1m om`).\n"
    header += "Paiement manuel : `payer <formule> <ta référence>`.\n\n"
    return header + f"Ton statut : *{user.subscription_status.value}* ({user.days_left} jour(s) restant(s))"


def status_text(user: User) -> str:
    return (
        f"📊 Statut : *{user.subscription_status.value}*\n"
        f"Jour(s) restant(s) : *{user.days_left}*\n"
        f"Plateforme : *{user.platform.value}*\n"
        f"ID : `{user.public_id}`"
    )


def create_manual_payment(user: User, period_key: str, reference: str) -> Payment | None:
    period_key = period_key.lower().strip()
    if period_key not in PREMIUM_PERIODS:
        return None
    payment = Payment(
        user=user,
        period_key=period_key,
        method=PaymentMethod.MANUAL,
        status=PaymentStatus.PENDING,
        reference=reference or "",
    )
    db.session.add(payment)
    db.session.commit()
    return payment


def gate_message(user: User) -> str:
    if user.subscription_status == SubscriptionStatus.EXPIRED:
        return EXPIRED.format(days=3)
    return UPGRADE
