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
| `payer 1m REF123` | Demande de paiement manuel | tous |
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
pytest -q   # 28 tests (modèles, bot, modules, API)
```
