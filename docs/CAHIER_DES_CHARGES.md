# CAHIER DES CHARGES — LAURE-UNIVERSEL (version améliorée)

Version 2 — reprend le cahier des charges initial et le complète par les
décisions techniques, les risques et les critères d'acceptation.

## 1. Présentation générale

**LAURE-UNIVERSEL** est un bot intelligent multi-plateforme (Telegram,
WhatsApp, Facebook, TikTok) couplé à une application mobile d'administration
(Flutter).

Le bot est joignable par **lien direct, numéro, email ou pseudo** — les champs
`pseudo` et `email` du modèle `User` servent de carte de visite numérique.

## 2. Fonctionnalités clés

| Domaine | Fonctionnalité | Statut |
|---|---|---|
| Accessibilité | Lien direct, numéro, email, pseudo | Partiel (champs en base) |
| Intelligence | Auto-réponse après 2 min d'inactivité | ✅ implémenté (Celery + Redis) |
| Éducation | Quiz IT / Sciences | ✅ implémenté |
| Éducation | Cours IT / Sciences | ✅ implémenté (back-office CRUD admin) |
| Divertissement | Devinettes Afrique / Monde | ✅ implémenté |
| Divertissement | Citations de motivation | ✅ implémenté |
| Divertissement | Jeux de dés | ✅ implémenté |
| Outils | Téléchargement vidéo/audio (yt-dlp) | ✅ implémenté (Premium) |
| Outils | Créateur de stickers | ✅ implémenté (Premium) |
| Monétisation | Essai gratuit 3 jours | ✅ implémenté |
| Monétisation | Premium 2 semaines → 2 ans | ✅ implémenté (6 formules) |
| Monétisation | Paiement manuel (validation admin) | ✅ implémenté |
| Monétisation | Paiement automatique | ✅ implémenté (Orange Money) |
| Admin | API d'administration REST | ✅ implémenté |
| Admin | Application Flutter | ✅ incluse (admin_app/, à compiler) |

## 3. Modèle économique

- **Gratuit** : 3 jours dès le premier message (compteur automatique, aucune
  carte requise).
- **Premium** : `2w` (2 semaines), `1m`, `3m`, `6m`, `1y`, `2y` — les durées
  s'additionnent lors des renouvellements.
- **Paiement** :
  - *Manuel* : l'utilisateur envoie `payer <formule> <référence>` ; un paiement
    `pending` est créé ; l'admin valide via l'API ; l'utilisateur est notifié
    dans sa conversation.
  - *Auto (Orange Money)* : `payer <formule> om` génère un lien de paiement ;
    l'utilisateur paie avec son compte OM ; la notification `/webhooks/orange`
    et le polling Celery vérifient le statut ; premium activé et utilisateur
    notifié automatiquement. Expiration après 30 min sans confirmation.

## 4. Architecture technique

```
Plateformes (TG / WA / FB / TikTok)
            │ webhooks HTTPS
            ▼
┌───────────────────────────┐     ┌──────────────┐
│  Flask (API + webhooks)   │────▶│  PostgreSQL  │
│  BotCore + adaptateurs    │     └──────────────┘
│  Modules métier           │     ┌──────────────┐
│  API admin REST           │────▶│    Redis     │
└───────────────────────────┘     └──────┬───────┘
            │ tâches asynchrones         │
            ▼                            ▼
      Celery worker + beat  (auto-réponse, notifications, sweep)
            │
            ▼
   App Flutter admin (phase 2)
```

- **Adaptateurs** : chaque plateforme implémente `send_text` / `send_file`.
  Telegram et Wassenger (WhatsApp) sont prêts ; Facebook passe par la Graph
  API ; TikTok est un stub (pas d'API de messagerie publique — accès Business
  à demander).
- **État de conversation** (quiz en cours, devinette) : Redis, clé par
  utilisateur.
- **Auto-réponse 2 min** : à chaque message inconnu, une tâche Celery pose une
  clé `auto_reply:*` avec TTL 120 s ; si aucune nouvelle activité entre-temps,
  le bot relance l'utilisateur.

## 5. Points d'attention / risques

1. **yt-dlp** : YouTube bloque régulièrement les IP datacenter — prévoir
   cookies, rotation de proxies, et une limite de taille (`MAX_FILE_MB`).
   WhatsApp refuse les gros fichiers : l'envoi est dégradé en message
   d'erreur propre.
2. **TikTok** : pas d'API messaging ouverte. Prévoir une stratégie
   « commentaires + lien en bio » en attendant l'accès Business.
3. **Paiement manuel** : risque de fausses références. L'API admin impose un
   token ; ajouter plus tard la validation par capture d'écran.
4. **Données personnelles** : ne stocker que le nécessaire (identifiant
   plateforme, nom affiché). Prévoir export/suppression sur demande.
5. **Coûts** : Wassenger est payant (par appareil) ; Telegram est gratuit.
   Démarrer par Telegram permet de tester sans frais avant d'ouvrir WhatsApp.

## 6. Critères d'acceptation

- Un nouvel utilisateur reçoit le menu après `aide`, en moins de 3 s.
- L'auto-réponse après 2 min d'inactivité part une seule fois (pas de spam).
- Un utilisateur en fin d'essai reçoit le message d'upgrade, perd les outils
  premium mais garde `aide`, `statut`, `abonnement`.
- Un paiement validé par l'admin active immédiatement le premium et notifie
  l'utilisateur sur sa plateforme d'origine.
- `pytest` vert sur toute la suite.
