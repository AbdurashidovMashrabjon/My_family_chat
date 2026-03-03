import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:firebase_core/firebase_core.dart';

import 'providers/auth_provider.dart';
import 'providers/chat_provider.dart';
import 'providers/websocket_provider.dart';
import 'screens/splash_screen.dart';
import 'screens/auth/phone_input_screen.dart';
import 'screens/chat/chat_list_screen.dart';
import 'utils/theme.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Firebase.initializeApp();
  runApp(const FamilyChatApp());
}

class FamilyChatApp extends StatelessWidget {
  const FamilyChatApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MultiProvider(
      providers: [
        ChangeNotifierProvider(create: (_) => AuthProvider()),
        ChangeNotifierProvider(create: (_) => ChatProvider()),
        ChangeNotifierProvider(create: (_) => WebSocketProvider()),
      ],
      child: MaterialApp(
        title: 'FamilyChat',
        debugShowCheckedModeBanner: false,
        theme: AppTheme.light(),
        darkTheme: AppTheme.dark(),
        themeMode: ThemeMode.system,
        home: const AppEntryPoint(),
        routes: {
          '/login': (_) => const PhoneInputScreen(),
          '/chats': (_) => const ChatListScreen(),
        },
      ),
    );
  }
}

class AppEntryPoint extends StatefulWidget {
  const AppEntryPoint({super.key});

  @override
  State<AppEntryPoint> createState() => _AppEntryPointState();
}

class _AppEntryPointState extends State<AppEntryPoint> {
  @override
  void initState() {
    super.initState();
    _initialize();
  }

  Future<void> _initialize() async {
    final auth = context.read<AuthProvider>();
    await auth.loadFromStorage();
  }

  @override
  Widget build(BuildContext context) {
    return Consumer<AuthProvider>(
      builder: (context, auth, _) {
        if (auth.isLoading) return const SplashScreen();
        if (auth.isAuthenticated) return const ChatListScreen();
        return const PhoneInputScreen();
      },
    );
  }
}
