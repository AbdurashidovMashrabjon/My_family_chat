import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../providers/websocket_provider.dart';
import '../../services/api_service.dart';
import '../../providers/auth_provider.dart';
import 'package:uuid/uuid.dart';
import 'package:intl/intl.dart';

class ChatScreen extends StatefulWidget {
  final Map<String, dynamic> chat;
  const ChatScreen({super.key, required this.chat});

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final _controller = TextEditingController();
  final _scrollController = ScrollController();
  final List<Map<String, dynamic>> _messages = [];
  bool _loadingMessages = true;
  bool _sending = false;

  @override
  void initState() {
    super.initState();
    _loadMessages();
    _setupWebSocket();
  }

  void _setupWebSocket() {
    final ws = context.read<WebSocketProvider>().service;
    ws.on('message.new', (data) {
      final msg = data['message'] as Map<String, dynamic>?;
      if (msg != null && msg['chat_id'] == widget.chat['id']) {
        setState(() => _messages.add(msg));
        _scrollToBottom();
        ws.markRead(widget.chat['id'], msg['id']);
      }
    });
  }

  Future<void> _loadMessages() async {
    try {
      final result = await ApiService.getMessages(widget.chat['id']);
      setState(() {
        _messages.addAll(result.cast<Map<String, dynamic>>());
        _loadingMessages = false;
      });
      WidgetsBinding.instance.addPostFrameCallback((_) => _scrollToBottom());
    } catch (e) {
      setState(() => _loadingMessages = false);
    }
  }

  void _scrollToBottom() {
    if (_scrollController.hasClients) {
      _scrollController.animateTo(
        _scrollController.position.maxScrollExtent,
        duration: const Duration(milliseconds: 300),
        curve: Curves.easeOut,
      );
    }
  }

  Future<void> _sendMessage() async {
    final text = _controller.text.trim();
    if (text.isEmpty || _sending) return;

    final clientId = const Uuid().v4();
    _controller.clear();

    // Optimistic update
    final myUser = context.read<AuthProvider>().user;
    final tempMsg = {
      'id': clientId,
      'chat_id': widget.chat['id'],
      'sender': myUser,
      'type': 'TEXT',
      'text': text,
      'created_at': DateTime.now().toIso8601String(),
      '_pending': true,
    };
    setState(() => _messages.add(tempMsg));
    _scrollToBottom();

    // Send via WebSocket
    context.read<WebSocketProvider>().service.sendMessage(
      chatId: widget.chat['id'],
      clientMsgId: clientId,
      type: 'TEXT',
      text: text,
    );
  }

  @override
  Widget build(BuildContext context) {
    final chatTitle = widget.chat['title'] ?? 'Chat';

    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: [
            CircleAvatar(
              radius: 18,
              child: Text(chatTitle[0].toUpperCase()),
            ),
            const SizedBox(width: 8),
            Expanded(child: Text(chatTitle, overflow: TextOverflow.ellipsis)),
          ],
        ),
      ),
      body: Column(
        children: [
          Expanded(
            child: _loadingMessages
                ? const Center(child: CircularProgressIndicator())
                : ListView.builder(
                    controller: _scrollController,
                    padding: const EdgeInsets.symmetric(vertical: 8),
                    itemCount: _messages.length,
                    itemBuilder: (context, i) => _MessageBubble(
                      message: _messages[i],
                      isMe: _messages[i]['sender']?['id'] ==
                          context.read<AuthProvider>().user?['id'],
                    ),
                  ),
          ),
          _InputBar(
            controller: _controller,
            onSend: _sendMessage,
          ),
        ],
      ),
    );
  }
}

class _MessageBubble extends StatelessWidget {
  final Map<String, dynamic> message;
  final bool isMe;
  const _MessageBubble({required this.message, required this.isMe});

  @override
  Widget build(BuildContext context) {
    final time = message['created_at'] != null
        ? DateFormat.jm().format(DateTime.parse(message['created_at']).toLocal())
        : '';

    return Align(
      alignment: isMe ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        margin: EdgeInsets.fromLTRB(isMe ? 64 : 8, 2, isMe ? 8 : 64, 2),
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        decoration: BoxDecoration(
          color: isMe
              ? Theme.of(context).primaryColor
              : Theme.of(context).colorScheme.surfaceVariant,
          borderRadius: BorderRadius.circular(16),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.end,
          mainAxisSize: MainAxisSize.min,
          children: [
            if (!isMe)
              Text(
                message['sender']?['first_name'] ?? '',
                style: TextStyle(
                  fontWeight: FontWeight.bold,
                  fontSize: 12,
                  color: isMe ? Colors.white70 : Theme.of(context).primaryColor,
                ),
              ),
            Text(
              message['text'] ?? '',
              style: TextStyle(color: isMe ? Colors.white : null),
            ),
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  time,
                  style: TextStyle(
                    fontSize: 10,
                    color: isMe ? Colors.white60 : Colors.grey,
                  ),
                ),
                if (isMe && (message['_pending'] == true))
                  const Padding(
                    padding: EdgeInsets.only(left: 4),
                    child: Icon(Icons.access_time, size: 12, color: Colors.white60),
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _InputBar extends StatelessWidget {
  final TextEditingController controller;
  final VoidCallback onSend;
  const _InputBar({required this.controller, required this.onSend});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
      decoration: BoxDecoration(
        color: Theme.of(context).scaffoldBackgroundColor,
        boxShadow: [BoxShadow(color: Colors.black12, blurRadius: 4)],
      ),
      child: Row(
        children: [
          Expanded(
            child: TextField(
              controller: controller,
              maxLines: null,
              keyboardType: TextInputType.multiline,
              textCapitalization: TextCapitalization.sentences,
              decoration: const InputDecoration(
                hintText: 'Message...',
                border: InputBorder.none,
                contentPadding: EdgeInsets.symmetric(horizontal: 12, vertical: 8),
              ),
            ),
          ),
          IconButton(
            icon: const Icon(Icons.send),
            color: Theme.of(context).primaryColor,
            onPressed: onSend,
          ),
        ],
      ),
    );
  }
}
