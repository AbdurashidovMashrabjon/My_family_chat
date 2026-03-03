import 'package:flutter/foundation.dart';
import '../services/websocket_service.dart';

class WebSocketProvider extends ChangeNotifier {
  final WebSocketService _service = WebSocketService();
  bool _connected = false;

  bool get connected => _connected;
  WebSocketService get service => _service;

  void initialize() {
    _service.on('ws.connected', (_) {
      _connected = true;
      notifyListeners();
    });
    _service.on('ws.disconnected', (_) {
      _connected = false;
      notifyListeners();
    });
    _service.connect();
  }

  @override
  void dispose() {
    _service.disconnect();
    super.dispose();
  }
}
