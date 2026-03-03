import 'dart:convert';
import 'dart:io';
import 'package:http/http.dart' as http;
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

const String _baseUrl = 'https://api.yourdomain.com/api';
const _storage = FlutterSecureStorage();

class ApiException implements Exception {
  final int statusCode;
  final String message;
  ApiException(this.statusCode, this.message);
  @override
  String toString() => 'ApiException($statusCode): $message';
}

class ApiService {
  static Future<String?> _getToken() async {
    return await _storage.read(key: 'access_token');
  }

  static Future<Map<String, String>> _headers({bool auth = true}) async {
    final headers = {'Content-Type': 'application/json'};
    if (auth) {
      final token = await _getToken();
      if (token != null) headers['Authorization'] = 'Bearer $token';
    }
    return headers;
  }

  static Map<String, dynamic> _parseResponse(http.Response response) {
    final data = jsonDecode(response.body);
    if (response.statusCode >= 400) {
      throw ApiException(
        response.statusCode,
        data['error'] ?? data['detail'] ?? 'Unknown error',
      );
    }
    return data is Map<String, dynamic> ? data : {'data': data};
  }

  static Future<Map<String, dynamic>> post(String path, Map<String, dynamic> body, {bool auth = true}) async {
    final response = await http.post(
      Uri.parse('$_baseUrl$path'),
      headers: await _headers(auth: auth),
      body: jsonEncode(body),
    ).timeout(const Duration(seconds: 30));
    return _parseResponse(response);
  }

  static Future<dynamic> get(String path, {Map<String, String>? query}) async {
    var uri = Uri.parse('$_baseUrl$path');
    if (query != null) uri = uri.replace(queryParameters: query);
    final response = await http.get(uri, headers: await _headers())
        .timeout(const Duration(seconds: 30));
    final body = jsonDecode(response.body);
    if (response.statusCode >= 400) {
      throw ApiException(response.statusCode, body['error'] ?? 'Error');
    }
    return body;
  }

  static Future<Map<String, dynamic>> patch(String path, Map<String, dynamic> body) async {
    final response = await http.patch(
      Uri.parse('$_baseUrl$path'),
      headers: await _headers(),
      body: jsonEncode(body),
    ).timeout(const Duration(seconds: 30));
    return _parseResponse(response);
  }

  static Future<void> delete(String path) async {
    final response = await http.delete(
      Uri.parse('$_baseUrl$path'),
      headers: await _headers(),
    ).timeout(const Duration(seconds: 30));
    if (response.statusCode >= 400) {
      final data = jsonDecode(response.body);
      throw ApiException(response.statusCode, data['error'] ?? 'Error');
    }
  }

  // Auth
  static Future<Map<String, dynamic>> requestOtp(String phone) async =>
      post('/auth/request-otp', {'phone': phone}, auth: false);

  static Future<Map<String, dynamic>> verifyOtp(String requestId, String otp) async =>
      post('/auth/verify-otp', {'request_id': requestId, 'otp': otp}, auth: false);

  static Future<Map<String, dynamic>> refreshToken(String refreshToken) async =>
      post('/auth/refresh', {'refresh_token': refreshToken}, auth: false);

  static Future<void> logout(String refreshToken) async =>
      post('/auth/logout', {'refresh_token': refreshToken});

  // Chats
  static Future<List<dynamic>> getChats() async => get('/chats') as Future<List<dynamic>>;

  static Future<Map<String, dynamic>> createDirectChat(String userId) async =>
      post('/chats/direct', {'user_id': userId});

  static Future<Map<String, dynamic>> createGroupChat(String title, List<String> memberIds) async =>
      post('/chats/group', {'title': title, 'member_ids': memberIds});

  // Messages
  static Future<List<dynamic>> getMessages(String chatId, {String? before, int limit = 50}) async {
    final query = {'limit': '$limit'};
    if (before != null) query['before'] = before;
    return get('/chats/$chatId/messages', query: query) as Future<List<dynamic>>;
  }

  static Future<Map<String, dynamic>> sendMessage(
      String chatId, String type, {String? text, String? attachmentId}) async =>
      post('/chats/$chatId/messages/send', {
        'type': type,
        if (text != null) 'text': text,
        if (attachmentId != null) 'attachment_id': attachmentId,
      });

  // Attachments
  static Future<Map<String, dynamic>> presignUpload(
      String fileName, String mimeType, int sizeBytes, String sha256) async =>
      post('/attachments/presign', {
        'file_name': fileName,
        'mime_type': mimeType,
        'size_bytes': sizeBytes,
        'sha256': sha256,
      });

  // App version check
  static Future<Map<String, dynamic>> checkVersion() async =>
      get('/app/version', query: {'platform': 'android'}) as Future<Map<String, dynamic>>;
}
