import 'package:flutter/material.dart';
import 'package:package_info_plus/package_info_plus.dart';
import 'package:url_launcher/url_launcher.dart';
import '../services/api_service.dart';

class UpdateBanner extends StatefulWidget {
  const UpdateBanner({super.key});

  @override
  State<UpdateBanner> createState() => _UpdateBannerState();
}

class _UpdateBannerState extends State<UpdateBanner> {
  bool _showBanner = false;
  Map<String, dynamic>? _versionInfo;

  @override
  void initState() {
    super.initState();
    _checkForUpdate();
  }

  Future<void> _checkForUpdate() async {
    try {
      final info = await PackageInfo.fromPlatform();
      final currentCode = int.tryParse(info.buildNumber) ?? 0;

      final server = await ApiService.checkVersion() as Map<String, dynamic>;
      final serverCode = server['latest_version_code'] as int? ?? 0;

      if (serverCode > currentCode && mounted) {
        setState(() {
          _showBanner = true;
          _versionInfo = server;
        });
      }
    } catch (_) {
      // Silently fail - don't show error for version check
    }
  }

  @override
  Widget build(BuildContext context) {
    if (!_showBanner || _versionInfo == null) return const SizedBox.shrink();

    return MaterialBanner(
      backgroundColor: Theme.of(context).primaryColor.withOpacity(0.1),
      content: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            'Update available: v${_versionInfo!['latest_version_name']}',
            style: const TextStyle(fontWeight: FontWeight.bold),
          ),
          Text(_versionInfo!['changelog'] ?? '', maxLines: 2, overflow: TextOverflow.ellipsis),
        ],
      ),
      actions: [
        TextButton(
          onPressed: () => setState(() => _showBanner = false),
          child: const Text('Later'),
        ),
        ElevatedButton(
          onPressed: () async {
            final url = _versionInfo!['apk_url'];
            if (url != null) await launchUrl(Uri.parse(url));
          },
          child: const Text('Download'),
        ),
      ],
    );
  }
}
