# PLAN DÉTAILLÉ & ÉTAPES — LAURE-UNIVERSEL

## Phase 1 — Cœur du bot (FAIT dans cette livraison)

| Jour | Étape | Livré |
|---|---|---|
| 1-2 | Infrastructure | Dockerfile + docker-compose (Flask, PostgreSQL, Redis, Celery worker/beat) |
| 2-3 | Cœur & DB | Modèles `User`, `Subscription`, `Payment` ; webhooks Telegram / Wassenger / Facebook / TikTok |
| 3-5 | Modules | Downloader (yt-dlp), Éducation (quiz + cours), Divertissement (devinettes, motivation, dés), Stickers |
| 5-6 | Tâches auto | Auto-réponse 2 min (Celery), notification admin, sweep des essais |
| 6-7 | API admin | REST : users, premium, paiements (approve/reject), stats |

## Phase 2 — Paiement auto & back-office (FAIT dans cette livraison)

1. **Paiement automatique** ✅
   - Intégration Orange Money Web Payment (dev → prod Cameroun) :
     `app/services/orange_money.py` + `app/services/payments.py`.
   - Lien de paiement envoyé dans la conversation ; webhook opérateur
     `/webhooks/orange` + polling Celery → activation auto du premium et
     notification utilisateur ; expiration 30 min (Celery beat).
   - Commandes bot : `payer <formule> om` et `payerauto <formule>`.
2. **Back-office des contenus** ✅
   - Modèle `ContentItem` + endpoints admin CRUD `/api/admin/content`
     (quiz, cours, devinettes, citations) ; les modules lisent la base d'abord,
     puis retombent sur les JSON d'origine.
   - Seed automatique des JSON au premier démarrage.
3. **App Flutter admin** ✅ (dans `admin_app/`, à compiler avec `flutter create .`)
   - Écrans : connexion (token admin), stats, liste users (premium/blocage),
     validation paiements. À venir : gestion des contenus, broadcast.

### Migration base existante (PostgreSQL déjà initialisé)

```sql
ALTER TABLE users ADD COLUMN IF NOT EXISTS phone VARCHAR(20);
ALTER TABLE payments ADD COLUMN IF NOT EXISTS amount FLOAT DEFAULT 0;
ALTER TABLE payments ADD COLUMN IF NOT EXISTS currency VARCHAR(8) DEFAULT 'USD';
ALTER TABLE payments ADD COLUMN IF NOT EXISTS payer_phone VARCHAR(20);
ALTER TABLE payments ADD COLUMN IF NOT EXISTS provider_ref VARCHAR(64);
ALTER TABLE payments ADD COLUMN IF NOT EXISTS payment_url VARCHAR(512);
ALTER TABLE payments ADD COLUMN IF NOT EXISTS notif_token VARCHAR(128);
ALTER TABLE payments ADD COLUMN IF NOT EXISTS provider VARCHAR(16) NOT NULL DEFAULT 'orange';
CREATE TABLE IF NOT EXISTS content_items (
  id SERIAL PRIMARY KEY,
  item_type VARCHAR(20) NOT NULL,
  subject VARCHAR(20),
  payload JSON NOT NULL,
  active BOOLEAN DEFAULT TRUE,
  created_at TIMESTAMPTZ
);
```

Un déploiement Docker frais recrée tout automatiquement (`db.create_all()` + seed).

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
pytest -q        # 41 tests : modèles, bot core, modules, API, Orange Money, contenus
```
