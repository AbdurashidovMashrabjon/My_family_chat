import 'package:flutter/foundation.dart';
import '../services/api_service.dart';

class ChatProvider extends ChangeNotifier {
  List<Map<String, dynamic>> _chats = [];
  bool _loading = false;

  List<Map<String, dynamic>> get chats => _chats;
  bool get loading => _loading;

  Future<void> loadChats() async {
    _loading = true;
    notifyListeners();
    try {
      final result = await ApiService.get('/chats');
      _chats = (result as List).cast<Map<String, dynamic>>();
    } catch (e) {
      debugPrint('Load chats error: $e');
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  void addOrUpdateChat(Map<String, dynamic> chat) {
    final idx = _chats.indexWhere((c) => c['id'] == chat['id']);
    if (idx >= 0) {
      _chats[idx] = chat;
    } else {
      _chats.insert(0, chat);
    }
    notifyListeners();
  }

  void updateLastMessage(String chatId, Map<String, dynamic> message) {
    final idx = _chats.indexWhere((c) => c['id'] == chatId);
    if (idx >= 0) {
      _chats[idx] = {..._chats[idx], 'last_message': message};
      // Move to top
      final chat = _chats.removeAt(idx);
      _chats.insert(0, chat);
      notifyListeners();
    }
  }
}
