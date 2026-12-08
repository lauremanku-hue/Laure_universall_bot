# Deploiement de LAURE-UNIVERSEL

## Voie A — Demarrage rapide (recommandee) : VPS + polling, sans domaine

Aucun nom de domaine, aucun certificat HTTPS, aucune validation Orange requis.
Seul prerequis : un serveur (VPS Ubuntu, ~10 000 FCFA/mois chez DigitalOcean,
Hetzner, Contabo...) ou meme un PC allume 24h/24.

### 1. Preparer le bot Telegram (5 min)

1. Sur Telegram, ouvre **@BotFather** -> `/newbot` -> choisis un nom et un
   identifiant. Note le **token** (format `123456:ABC-DEF...`).
2. Ouvre **@userinfobot** -> il affiche ton **Id** (ex : `123456789`).
   C'est ton identifiant admin.

### 2. Installer le serveur (10 min)

```bash
# Sur le VPS (Ubuntu 22/24)
sudo apt update && sudo apt install -y docker.io docker-compose-v2 git
sudo usermod -aG docker $USER   # puis deconnexion/reconnexion
```

```bash
git clone https://github.com/lauremanku-hue/Laure_universall_bot.git
cd Laure_universall_bot
cp .env.example .env
nano .env
```

Renseigner au minimum :

```
SECRET_KEY=une-longue-chaine-aleatoire
ADMIN_TOKEN=un-token-admin-secret
ADMIN_CHAT_IDS=123456789          # ton Id Telegram (etape 1)
TELEGRAM_BOT_TOKEN=123456:ABC...  # le token BotFather
ADMIN_MSISDN=237686683246
ADMIN_WHATSAPP=237659867487
PAYMENT_PROVIDER=notchpay         # laisser orange si pas encore de cles
```

### 3. Lancer (5 min)

```bash
docker compose up -d --build
docker compose logs -f poller    # doit afficher "LAURE-UNIVERSEL a l'ecoute"
```

Verifie : requete HTTP sur `http://localhost:5000/health` -> `{"status": "ok"}`.

### 4. Tester (5 min)

Ecris a ton bot sur Telegram :

| Message | Resultat attendu |
|---|---|
| `aide` | menu du bot |
| `statut` | trial 3 jours |
| `payer 1m` | numero OM 237686683246 + reference a 6 caracteres |
| `quiz sciences` | quiz |

Puis paie reellement 2 500 XAF sur ton OM avec la reference affichee, et
valide depuis ton interface admin (etape 5) -> le Premium s'active.

### 5. Administrer

- **API admin** (Bearer `ADMIN_TOKEN`) : `GET /api/admin/payments`,
  `POST /api/admin/payments/<id>/approve`.
- **App Flutter** (`admin_app/`) : `flutter run` sur ton telephone, same API.

```bash
# Exemple : valider un paiement en attente
POST /api/admin/payments/<ID>/approve
Authorization: Bearer $ADMIN_TOKEN
```

### Commandes utiles

```bash
docker compose ps                 # etat des services
docker compose logs -f api        # logs API
docker compose restart poller     # relancer le bot
docker compose down               # tout arreter (les donnees restent)
```

## Voie B — Production complete (plus tard)

Quand le volume augmente : nom de domaine + HTTPS + webhooks Telegram et
NotchPay/Orange. Ajouter un reverse proxy (Caddy le plus simple) :

```
ton-domaine.com {
  reverse_proxy localhost:5000
}
```

Puis dans `.env` :

```
ORANGE_NOTIF_URL=https://ton-domaine.com/webhooks/orange
NOTCHPAY_CALLBACK_URL=https://ton-domaine.com/paiement/retour
```

Et enregistrer le webhook Telegram (requete POST vers api.telegram.org,
methode `setWebhook`, parametre `url=https://ton-domaine.com/webhooks/telegram`).

Le service `poller` devient inutile en mode webhook : `docker compose stop poller`.

## Depannage

| Probleme | Solution |
|---|---|
| `poller` redemarre en boucle | `TELEGRAM_BOT_TOKEN` invalide -> verifier BotFather |
| 401/403 API admin | Header `Authorization: Bearer <ADMIN_TOKEN>` manquant |
| Paiement non active | Verifier `docker compose logs -f worker` (tache `poll_orange_payment`) |
| Base perdue | Le volume `pgdata` conserve les donnees meme apres `down` |
