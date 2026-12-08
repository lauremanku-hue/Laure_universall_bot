# App admin LAURE-UNIVERSEL (Flutter)

Application d'administration : statistiques, utilisateurs (premium/blocage),
validation des paiements, gestion des contenus.

## Génération du projet

Les dossiers plateformes (android/, ios/, web/...) ne sont pas versionnés :
Flutter les génère.

```bash
cd admin_app
flutter create . --org cm.laure --project-name laure_admin
flutter pub get
flutter run
```

## Configuration

Au premier lancement, saisir :

- **URL du serveur** : ex. `https://ton-domaine.com` (ou `http://10.0.2.2:5000`
  pour tester contre Docker en local depuis l'émulateur Android)
- **Token admin** : la valeur de `ADMIN_TOKEN` du serveur
