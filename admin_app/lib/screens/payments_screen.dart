import 'package:flutter/material.dart';

import '../api_client.dart';

class PaymentsScreen extends StatefulWidget {
  const PaymentsScreen({super.key, required this.client});

  final ApiClient client;

  @override
  State<PaymentsScreen> createState() => _PaymentsScreenState();
}

class _PaymentsScreenState extends State<PaymentsScreen> {
  List<dynamic>? _payments;
  String _filter = 'pending';

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final payments = await widget.client.payments(
        status: _filter == 'all' ? null : _filter,
      );
      if (!mounted) return;
      setState(() => _payments = payments);
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text('Erreur : $e')));
    }
  }

  Future<void> _decide(Map<String, dynamic> payment, bool approve) async {
    try {
      if (approve) {
        await widget.client.approvePayment(payment['public_id'] as String);
      } else {
        await widget.client.rejectPayment(payment['public_id'] as String);
      }
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(approve ? 'Paiement validé ✅' : 'Paiement rejeté')),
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
      appBar: AppBar(
        title: const Text('Paiements'),
        actions: [
          DropdownButton<String>(
            value: _filter,
            underline: const SizedBox(),
            items: const [
              DropdownMenuItem(value: 'pending', child: Text('En attente')),
              DropdownMenuItem(value: 'approved', child: Text('Validés')),
              DropdownMenuItem(value: 'rejected', child: Text('Rejetés')),
              DropdownMenuItem(value: 'all', child: Text('Tous')),
            ],
            onChanged: (value) {
              if (value == null) return;
              setState(() => _filter = value);
              _load();
            },
          ),
          const SizedBox(width: 12),
        ],
      ),
      body: _payments == null
          ? const Center(child: CircularProgressIndicator())
          : _payments!.isEmpty
              ? const Center(child: Text('Aucun paiement'))
              : RefreshIndicator(
                  onRefresh: _load,
                  child: ListView.builder(
                    itemCount: _payments!.length,
                    itemBuilder: (context, index) {
                      final payment = _payments![index] as Map<String, dynamic>;
                      final pending = payment['status'] == 'pending';
                      return Card(
                        margin: const EdgeInsets.symmetric(
                            horizontal: 12, vertical: 6),
                        child: ListTile(
                          title: Text(
                            '${payment['period_label']} — ${payment['amount'] ?? payment['price']} '
                            '${payment['currency']} (${payment['method']})',
                            style: const TextStyle(fontWeight: FontWeight.w600),
                          ),
                          subtitle: Text(
                            'Utilisateur : ${payment['user']}\n'
                            'Réf : ${payment['reference'] ?? '—'} · ${payment['status']}',
                          ),
                          isThreeLine: true,
                          trailing: pending
                              ? Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    IconButton(
                                      icon: const Icon(Icons.check,
                                          color: Colors.green),
                                      tooltip: 'Valider',
                                      onPressed: () => _decide(payment, true),
                                    ),
                                    IconButton(
                                      icon: const Icon(Icons.close,
                                          color: Colors.red),
                                      tooltip: 'Rejeter',
                                      onPressed: () => _decide(payment, false),
                                    ),
                                  ],
                                )
                              : null,
                        ),
                      );
                    },
                  ),
                ),
    );
  }
}
