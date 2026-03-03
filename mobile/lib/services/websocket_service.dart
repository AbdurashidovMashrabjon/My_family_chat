import 'dart:async';
import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

const String _wsUrl = 'wss://api.yourdomain.com/ws';
const _storage = FlutterSecureStorage();

typedef EventCallback = void Function(Map<String, dynamic> data);

class WebSocketService {
  WebSocketChannel? _channel;
  StreamSubscription? _subscription;
  bool _connected = false;
  bool _shouldReconnect = true;
  int _reconnectAttempts = 0;
  Timer? _reconnectTimer;
  Timer? _pingTimer;

  final Map<String, List<EventCallback>> _listeners = {};

  bool get isConnected => _connected;

  Future<void> connect() async {
    final token = await _storage.read(key: 'access_token');
    if (token == null) return;

    _shouldReconnect = true;
    _doConnect(token);
  }

  void _doConnect(String token) {
    try {
      final uri = Uri.parse('$_wsUrl?token=$token');
      _channel = WebSocketChannel.connect(uri);
      _subscription = _channel!.stream.listen(
        _onMessage,
        onError: _onError,
        onDone: _onDone,
      );
      _connected = true;
      _reconnectAttempts = 0;
      _startPing();
      emit('ws.connected', {});
      debugPrint('WebSocket connected');
    } catch (e) {
      debugPrint('WebSocket connect error: $e');
      _scheduleReconnect();
    }
  }

  void _onMessage(dynamic raw) {
    try {
      final data = jsonDecode(raw as String) as Map<String, dynamic>;
      final type = data['type'] as String?;
      if (type != null) {
        emit(type, data);
      }
    } catch (e) {
      debugPrint('WS parse error: $e');
    }
  }

  void _onError(dynamic error) {
    debugPrint('WebSocket error: $error');
    _connected = false;
    emit('ws.error', {'error': error.toString()});
    _scheduleReconnect();
  }

  void _onDone() {
    debugPrint('WebSocket closed');
    _connected = false;
    _pingTimer?.cancel();
    emit('ws.disconnected', {});
    if (_shouldReconnect) _scheduleReconnect();
  }

  void _scheduleReconnect() {
    _reconnectAttempts++;
    final delay = Duration(seconds: _reconnectAttempts.clamp(1, 30));
    _reconnectTimer = Timer(delay, () async {
      final token = await _storage.read(key: 'access_token');
      if (token != null && _shouldReconnect) _doConnect(token);
    });
  }

  void _startPing() {
    _pingTimer?.cancel();
    _pingTimer = Timer.periodic(const Duration(seconds: 30), (_) {
      if (_connected) send({'type': 'presence.ping'});
    });
  }

  void send(Map<String, dynamic> data) {
    if (_connected && _channel != null) {
      _channel!.sink.add(jsonEncode(data));
    }
  }

  void sendMessage({
    required String chatId,
    required String clientMsgId,
    required String type,
    String? text,
    String? attachmentId,
  }) {
    send({
      'type': 'message.send',
      'chat_id': chatId,
      'client_msg_id': clientMsgId,
      'type': type,
      if (text != null) 'text': text,
      if (attachmentId != null) 'attachment_id': attachmentId,
    });
  }

  void markRead(String chatId, String messageId) {
    send({'type': 'message.read', 'chat_id': chatId, 'message_id': messageId});
  }

  void sendTypingStart(String chatId) {
    send({'type': 'typing.start', 'chat_id': chatId});
  }

  void sendTypingStop(String chatId) {
    send({'type': 'typing.stop', 'chat_id': chatId});
  }

  void on(String event, EventCallback callback) {
    _listeners.putIfAbsent(event, () => []).add(callback);
  }

  void off(String event, EventCallback callback) {
    _listeners[event]?.remove(callback);
  }

  void emit(String event, Map<String, dynamic> data) {
    for (final cb in _listeners[event] ?? []) {
      try {
        cb(data);
      } catch (e) {
        debugPrint('Event handler error for $event: $e');
      }
    }
  }

  void disconnect() {
    _shouldReconnect = false;
    _reconnectTimer?.cancel();
    _pingTimer?.cancel();
    _subscription?.cancel();
    _channel?.sink.close();
    _connected = false;
  }
}
