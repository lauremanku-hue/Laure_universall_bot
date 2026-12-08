import 'dart:convert';

import 'package:http/http.dart' as http;

class ApiException implements Exception {
  ApiException(this.message);
  final String message;

  @override
  String toString() => message;
}

class ApiClient {
  ApiClient({required this.baseUrl, required this.token});

  final String baseUrl;
  final String token;

  Map<String, String> get _headers => {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
      };

  Uri _uri(String path, [Map<String, String>? query]) =>
      Uri.parse('$baseUrl/api/admin$path').replace(queryParameters: query);

  dynamic _decode(http.Response response) {
    final body = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode >= 400) {
      throw ApiException(body['error'] ?? 'Erreur ${response.statusCode}');
    }
    return body;
  }

  Future<Map<String, dynamic>> stats() async {
    final response = await http.get(_uri('/stats'), headers: _headers);
    return Map<String, dynamic>.from(_decode(response) as Map);
  }

  Future<List<dynamic>> users() async {
    final response = await http.get(_uri('/users'), headers: _headers);
    return (_decode(response) as Map)['users'] as List;
  }

  Future<List<dynamic>> payments({String? status}) async {
    final response = await http.get(
      _uri('/payments', status != null ? {'status': status} : null),
      headers: _headers,
    );
    return (_decode(response) as Map)['payments'] as List;
  }

  Future<void> approvePayment(String publicId) async {
    final response = await http.post(
      _uri('/payments/$publicId/approve'),
      headers: _headers,
    );
    _decode(response);
  }

  Future<void> rejectPayment(String publicId) async {
    final response = await http.post(
      _uri('/payments/$publicId/reject'),
      headers: _headers,
    );
    _decode(response);
  }

  Future<Map<String, dynamic>> grantPremium(String publicId, String period) async {
    final response = await http.post(
      _uri('/users/$publicId/premium'),
      headers: _headers,
      body: jsonEncode({'period': period}),
    );
    return Map<String, dynamic>.from(_decode(response) as Map);
  }

  Future<Map<String, dynamic>> updateUser(String publicId, Map<String, dynamic> data) async {
    final response = await http.patch(
      _uri('/users/$publicId'),
      headers: _headers,
      body: jsonEncode(data),
    );
    return Map<String, dynamic>.from(_decode(response) as Map);
  }

  Future<List<dynamic>> content({String? type}) async {
    final response = await http.get(
      _uri('/content', type != null ? {'type': type} : null),
      headers: _headers,
    );
    return (_decode(response) as Map)['content'] as List;
  }

  Future<void> deleteContent(int id) async {
    final response = await http.delete(_uri('/content/$id'), headers: _headers);
    _decode(response);
  }
}
