import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:intl/intl.dart';
import '../../providers/auth_provider.dart';
import '../../providers/chat_provider.dart';
import '../../providers/websocket_provider.dart';
import 'chat_screen.dart';
import '../update_banner.dart';

class ChatListScreen extends StatefulWidget {
  const ChatListScreen({super.key});

  @override
  State<ChatListScreen> createState() => _ChatListScreenState();
}

class _ChatListScreenState extends State<ChatListScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      context.read<ChatProvider>().loadChats();
      _listenToWebSocket();
    });
  }

  void _listenToWebSocket() {
    final ws = context.read<WebSocketProvider>().service;
    ws.on('message.new', (data) {
      final message = data['message'];
      if (message != null) {
        context.read<ChatProvider>().updateLastMessage(message['chat_id'], message);
      }
    });
  }

  String _formatTime(String? isoTime) {
    if (isoTime == null) return '';
    final dt = DateTime.parse(isoTime).toLocal();
    final now = DateTime.now();
    if (dt.day == now.day && dt.month == now.month && dt.year == now.year) {
      return DateFormat.jm().format(dt);
    }
    return DateFormat.MMMd().format(dt);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('FamilyChat'),
        actions: [
          IconButton(
            icon: const Icon(Icons.more_vert),
            onPressed: () => _showMenu(context),
          ),
        ],
      ),
      body: Column(
        children: [
          const UpdateBanner(),
          Expanded(
            child: Consumer<ChatProvider>(
              builder: (context, provider, _) {
                if (provider.loading && provider.chats.isEmpty) {
                  return const Center(child: CircularProgressIndicator());
                }
                if (provider.chats.isEmpty) {
                  return const Center(
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(Icons.chat_bubble_outline, size: 64, color: Colors.grey),
                        SizedBox(height: 16),
                        Text('No chats yet', style: TextStyle(color: Colors.grey)),
                      ],
                    ),
                  );
                }
                return ListView.builder(
                  itemCount: provider.chats.length,
                  itemBuilder: (context, i) {
                    final chat = provider.chats[i];
                    final lastMsg = chat['last_message'];
                    return ListTile(
                      leading: CircleAvatar(
                        backgroundImage: chat['photo_url'] != null
                            ? NetworkImage(chat['photo_url'])
                            : null,
                        child: chat['photo_url'] == null
                            ? Text((chat['title'] ?? '?')[0].toUpperCase())
                            : null,
                      ),
                      title: Text(
                        chat['title'] ?? chat['type'] ?? 'Chat',
                        style: const TextStyle(fontWeight: FontWeight.w600),
                      ),
                      subtitle: lastMsg != null
                          ? Text(lastMsg['text'] ?? '[${lastMsg['type']}]',
                              maxLines: 1, overflow: TextOverflow.ellipsis)
                          : null,
                      trailing: Text(
                        _formatTime(lastMsg?['created_at']),
                        style: const TextStyle(color: Colors.grey, fontSize: 12),
                      ),
                      onTap: () => Navigator.push(context, MaterialPageRoute(
                        builder: (_) => ChatScreen(chat: chat),
                      )),
                    );
                  },
                );
              },
            ),
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton(
        onPressed: _showNewChatDialog,
        child: const Icon(Icons.edit),
      ),
    );
  }

  void _showNewChatDialog() {
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('New Chat'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            ListTile(
              leading: const Icon(Icons.person),
              title: const Text('Direct Message'),
              onTap: () { Navigator.pop(ctx); _startDirectChat(); },
            ),
            ListTile(
              leading: const Icon(Icons.group),
              title: const Text('New Group'),
              onTap: () { Navigator.pop(ctx); _createGroupChat(); },
            ),
          ],
        ),
      ),
    );
  }

  void _startDirectChat() {
    // TODO: show user search
  }

  void _createGroupChat() {
    // TODO: show group creation dialog
  }

  void _showMenu(BuildContext context) {
    showModalBottomSheet(
      context: context,
      builder: (_) => Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          ListTile(
            leading: const Icon(Icons.settings),
            title: const Text('Settings'),
            onTap: () => Navigator.pop(context),
          ),
          ListTile(
            leading: const Icon(Icons.logout),
            title: const Text('Logout'),
            onTap: () {
              Navigator.pop(context);
              context.read<AuthProvider>().logout();
            },
          ),
        ],
      ),
    );
  }
}
