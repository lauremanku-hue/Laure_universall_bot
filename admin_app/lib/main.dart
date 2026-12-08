import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api_client.dart';
import 'screens/dashboard_screen.dart';
import 'screens/login_screen.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final prefs = await SharedPreferences.getInstance();
  final baseUrl = prefs.getString('baseUrl') ?? '';
  final token = prefs.getString('adminToken') ?? '';
  runApp(LaureAdminApp(
    initialClient: (baseUrl.isNotEmpty && token.isNotEmpty)
        ? ApiClient(baseUrl: baseUrl, token: token)
        : null,
  ));
}

class LaureAdminApp extends StatelessWidget {
  const LaureAdminApp({super.key, this.initialClient});

  final ApiClient? initialClient;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'LAURE-UNIVERSEL Admin',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF7C3AED)),
        useMaterial3: true,
      ),
      home: initialClient == null
          ? const LoginScreen()
          : DashboardScreen(client: initialClient!),
    );
  }
}
