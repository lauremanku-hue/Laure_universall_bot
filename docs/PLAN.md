# PLAN DÉTAILLÉ & ÉTAPES — LAURE-UNIVERSEL

## Phase 1 — Cœur du bot (FAIT dans cette livraison)

| Jour | Étape | Livré |
|---|---|---|
| 1-2 | Infrastructure | Dockerfile + docker-compose (Flask, PostgreSQL, Redis, Celery worker/beat) |
| 2-3 | Cœur & DB | Modèles `User`, `Subscription`, `Payment` ; webhooks Telegram / Wassenger / Facebook / TikTok |
| 3-5 | Modules | Downloader (yt-dlp), Éducation (quiz + cours), Divertissement (devinettes, motivation, dés), Stickers |
| 5-6 | Tâches auto | Auto-réponse 2 min (Celery), notification admin, sweep des essais |
| 6-7 | API admin | REST : users, premium, paiements (approve/reject), stats |

## Phase 2 — Paiement auto & réplication des contenus

1. **Paiement automatique**
   - Intégrer un opérateur Mobile Money (MTN MoMo API / Orange Money) ou Stripe.
   - Webhook opérateur → endpoint `/api/payments/webhook` → activation auto.
2. **Back-office des contenus**
   - Endpoints admin CRUD sur quiz / cours / devinettes (aujourd'hui en JSON).
   - Export/import JSON pour alimentation massive.
3. **App Flutter admin**
   - Écrans : connexion (token admin), stats, liste users, validation paiements,
     broadcast de messages.
   - L'API REST existante couvre déjà tous ces besoins.

## Phase 3 — Croissance

1. **Référencement** : page d'accueil publique (pseudo/email → QR code par
   plateforme) pour « lien direct, numéro, email ou pseudo ».
2. **Fidélisation** : streaks de quiz, classement hebdo, badges.
3. **Multi-langue** : colonne `language` déjà en base — ajouter des
   dictionnaires de traduction par module.
4. **Observabilité** : Sentry, métriques Prometheus, sauvegardes PostgreSQL
   automatiques.
5. **Sécurité** : rate-limiting des webhooks (Flask-Limiter), rotation du token
   admin, 2FA sur l'app admin.

## Runbook déploiement

```bash
cp .env.example .env          # remplir les tokens
docker compose up -d --build  # api + worker + beat + postgres + redis
curl localhost:5000/health    # {"status": "ok", ...}

# Webhook Telegram (une fois), avec l'URL publique du serveur :
curl "https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/setWebhook" \
     -d "url=https://TON-DOMAINE/webhooks/telegram"
```

## Tests

```bash
pip install -r requirements.txt
pytest -q        # 28 tests : modèles, bot core, modules, API
```
