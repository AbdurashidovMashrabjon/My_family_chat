import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import '../services/api_service.dart';

const _storage = FlutterSecureStorage();

class AuthProvider extends ChangeNotifier {
  Map<String, dynamic>? _user;
  bool _isLoading = true;
  String? _error;
  String? _otpRequestId;

  bool get isAuthenticated => _user != null;
  bool get isLoading => _isLoading;
  Map<String, dynamic>? get user => _user;
  String? get error => _error;

  Future<void> loadFromStorage() async {
    try {
      final token = await _storage.read(key: 'access_token');
      if (token != null) {
        // Try to load user profile
        final userData = await ApiService.get('/me');
        _user = userData;
      }
    } catch (e) {
      // Token invalid - clear storage
      await _storage.deleteAll();
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  Future<String?> requestOtp(String phone) async {
    _error = null;
    try {
      final result = await ApiService.requestOtp(phone);
      _otpRequestId = result['request_id'];
      return null;
    } on ApiException catch (e) {
      _error = e.message;
      notifyListeners();
      return e.message;
    }
  }

  Future<String?> verifyOtp(String otp) async {
    if (_otpRequestId == null) return 'No OTP request found';
    _error = null;
    try {
      final result = await ApiService.verifyOtp(_otpRequestId!, otp);
      await _storage.write(key: 'access_token', value: result['access_token']);
      await _storage.write(key: 'refresh_token', value: result['refresh_token']);
      _user = result['user'];
      notifyListeners();
      return null;
    } on ApiException catch (e) {
      _error = e.message;
      notifyListeners();
      return e.message;
    }
  }

  Future<void> logout() async {
    final refreshToken = await _storage.read(key: 'refresh_token');
    if (refreshToken != null) {
      try {
        await ApiService.logout(refreshToken);
      } catch (_) {}
    }
    await _storage.deleteAll();
    _user = null;
    notifyListeners();
  }
}
