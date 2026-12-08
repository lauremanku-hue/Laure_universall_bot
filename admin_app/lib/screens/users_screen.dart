import 'package:flutter/material.dart';

import '../api_client.dart';

const _periods = {
  '2w': '2 semaines',
  '1m': '1 mois',
  '3m': '3 mois',
  '6m': '6 mois',
  '1y': '1 an',
  '2y': '2 ans',
};

class UsersScreen extends StatefulWidget {
  const UsersScreen({super.key, required this.client});

  final ApiClient client;

  @override
  State<UsersScreen> createState() => _UsersScreenState();
}

class _UsersScreenState extends State<UsersScreen> {
  List<dynamic>? _users;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final users = await widget.client.users();
      if (!mounted) return;
      setState(() => _users = users);
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text('Erreur : $e')));
    }
  }

  Future<void> _grantPremium(Map<String, dynamic> user) async {
    final period = await showDialog<String>(
      context: context,
      builder: (context) => SimpleDialog(
        title: const Text('Choisir une formule'),
        children: _periods.entries
            .map(
              (entry) => SimpleDialogOption(
                onPressed: () => Navigator.pop(context, entry.key),
                child: Text('${entry.value} (${entry.key})'),
              ),
            )
            .toList(),
      ),
    );
    if (period == null) return;
    try {
      await widget.client.grantPremium(user['public_id'] as String, period);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Premium ${_periods[period]} accordé ✅')),
      );
      _load();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text('Erreur : $e')));
    }
  }

  Future<void> _toggleBlock(Map<String, dynamic> user) async {
    try {
      await widget.client.updateUser(
        user['public_id'] as String,
        {'blocked': user['status'] != 'blocked'},
      );
      _load();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text('Erreur : $e')));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Utilisateurs')),
      body: _users == null
          ? const Center(child: CircularProgressIndicator())
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView.builder(
                itemCount: _users!.length,
                itemBuilder: (context, index) {
                  final user = _users![index] as Map<String, dynamic>;
                  final blocked = user['status'] == 'blocked';
                  return ListTile(
                    leading: CircleAvatar(
                      child: Text(
                        (user['display_name'] ?? '?')
                            .toString()
                            .substring(0, 1)
                            .toUpperCase(),
                      ),
                    ),
                    title: Text(user['display_name'] ?? user['public_id']),
                    subtitle: Text(
                      '${user['platform']} · ${user['status']} · ${user['days_left']} j restants',
                    ),
                    trailing: PopupMenuButton<String>(
                      onSelected: (value) {
                        if (value == 'premium') _grantPremium(user);
                        if (value == 'block') _toggleBlock(user);
                      },
                      itemBuilder: (context) => [
                        const PopupMenuItem(
                          value: 'premium',
                          child: Text('Accorder Premium'),
                        ),
                        PopupMenuItem(
                          value: 'block',
                          child: Text(blocked ? 'Débloquer' : 'Bloquer'),
                        ),
                      ],
                    ),
                  );
                },
              ),
            ),
    );
  }
}
