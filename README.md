# LAURE-UNIVERSEL 🤖

Bot intelligent **multi-plateforme** (Telegram, WhatsApp, Facebook, TikTok) :
éducation, divertissement, outils de téléchargement et monétisation intégrée.

## Fonctionnalités

- 📚 **Éducation** — quiz IT/Sciences interactifs, cours structurés
- 🎉 **Divertissement** — devinettes (Afrique/Monde), citations de motivation, jeux de dés
- 🛠 **Outils Premium** — téléchargement vidéo/audio (yt-dlp), créateur de stickers
- ⏰ **Auto-réponse** — relance l'utilisateur après 2 min d'inactivité (Celery + Redis)
- 💳 **Monétisation** — essai gratuit 3 jours, premium de 2 semaines à 2 ans,
  paiement manuel validé par l'admin (paiement auto prévu en phase 2)
- 🛡 **API admin REST** — utilisateurs, abonnements, paiements, statistiques

## Démarrage rapide (Docker)

```bash
cp .env.example .env         # remplir les tokens (Telegram en priorité)
docker compose up -d --build
curl localhost:5000/health
```

Puis déclarer le webhook Telegram avec l'URL publique du serveur :

```
https://api.telegram.org/bot<TOKEN>/setWebhook?url=https://TON-DOMAINE/webhooks/telegram
```

## Démarrage local (dev)

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
flask --app wsgi run --debug     # ou: python wsgi.py
celery -A app.tasks.celery_app.celery worker --loglevel=info
celery -A app.tasks.celery_app.celery beat --loglevel=info
```

## Commandes du bot

| Commande | Description | Accès |
|---|---|---|
| `aide` | Menu complet | tous |
| `quiz it` / `quiz sciences` | Quiz interactif | tous |
| `cours it 1` | Lire un cours | tous |
| `devinette` / `devinette monde` | Devinette | tous |
| `motivation` | Citation du jour | tous |
| `de 2` | Lancer 2 dés | tous |
| `telecharger <lien>` / `audio <lien>` | Téléchargement | premium |
| `sticker <texte>` | Créer un sticker | premium |
| `abonnement` | Tarifs + statut | tous |
| `payer 1m REF123` | Paiement manuel (référence) | tous |
| `payer 1m` | Paiement manuel simple : numéro OM + référence auto | tous |
| `payer 1m om` | Paiement auto (lien NotchPay / Orange) | tous |
| `payerauto 1m` | Raccourci paiement Orange Money | tous |
| `statut` | Jours restants | tous |

## API admin

Toutes les routes nécessitent `Authorization: Bearer $ADMIN_TOKEN`.

```
GET    /api/admin/users
GET    /api/admin/users/<id>
PATCH  /api/admin/users/<id>          # email, pseudo, blocked
POST   /api/admin/users/<id>/premium  # {"period": "1m"}
GET    /api/admin/payments?status=pending
POST   /api/admin/payments/<id>/approve
POST   /api/admin/payments/<id>/reject
GET    /api/admin/subscriptions
GET    /api/admin/stats
```

## Deploiement

Guide complet pas a pas : [docs/DEPLOIEMENT.md](docs/DEPLOIEMENT.md)
(VPS + polling Telegram, sans domaine requis).

## Paiement automatique (NotchPay ou Orange Money)

Deux fournisseurs au choix via `PAYMENT_PROVIDER` dans `.env` :

- **`notchpay`** (recommandé, clés immédiates) : agréateur camerounais,
  canal Orange Money + MTN MoMo. Créer un compte sur
  [business.notchpay.co](https://business.notchpay.co), récupérer les clés dans
  **Settings > API Keys** puis renseigner `NOTCHPAY_PUBLIC_KEY`,
  `NOTCHPAY_PRIVATE_KEY`, `NOTCHPAY_WEBHOOK_SECRET` et
  `NOTCHPAY_CALLBACK_URL=https://ton-domaine/paiement/retour`.
  Enregistrer le webhook `https://ton-domaine/webhooks/notchpay`
  (événements `payment.complete`, `payment.failed`).
- **`orange`** (direct, délai 1-2 semaines) : créer une application sur
  [developer.orange.com](https://developer.orange.com) avec l'API
  **Orange Money Web Payment** (Cameroun) : récupérer
  `ORANGE_CLIENT_ID`, `ORANGE_CLIENT_SECRET` et `ORANGE_MERCHANT_KEY`.
2. Renseigner les variables `ORANGE_*` dans `.env` :
   - sandbox : `ORANGE_ENV=dev`, `ORANGE_CURRENCY=OUV`
   - production : `ORANGE_ENV=prod`, `ORANGE_CURRENCY=XAF`
   - `ORANGE_NOTIF_URL=https://ton-domaine/webhooks/orange`
3. Le flux (identique pour les deux fournisseurs) : `payer 1m om` →
   le bot envoie un **lien de paiement** → l'utilisateur paie →
   notification `/webhooks/notchpay` ou `/webhooks/orange` +
   vérification du statut (polling Celery) → premium activé automatiquement et
   notification envoyée. Sans confirmation en 30 min, le paiement expire.

Tarifs OM (XAF) : 2w=1 500 · 1m=2 500 · 3m=6 000 · 6m=10 000 · 1y=18 000 · 2y=30 000.

## App admin Flutter## App admin Flutter

Voir [admin_app/README.md](admin_app/README.md) : stats, utilisateurs
(premium/blocage), validation des paiements — consomme l'API REST existante.

## Architecture

Voir [docs/CAHIER_DES_CHARGES.md](docs/CAHIER_DES_CHARGES.md) (cahier des
charges amélioré) et [docs/PLAN.md](docs/PLAN.md) (roadmap détaillée).

```
Flask (webhooks + API) ── PostgreSQL (users, subscriptions, payments)
        │
        ├── Redis (état de conversation, files Celery)
        │
        └── Celery worker + beat (auto-réponse 2 min, notifications admin)

Adaptateurs par plateforme : Telegram · Wassenger (WhatsApp) · Facebook · TikTok (stub)
```

## Tests

```bash
pytest -q   # 52 tests (modèles, bot, modules, API, Orange Money, contenus)
```
