import 'dart:convert';
import 'package:http/http.dart' as http;
import '../models/workspace.dart';
import '../models/governance.dart';

class ApiService {
  final String baseUrl;
  final http.Client _client;

  ApiService({
    this.baseUrl = '',
    http.Client? client,
  }) : _client = client ?? http.Client();

  Map<String, String> _headers([String? userEmail]) => {
    'Content-Type': 'application/json',
    'Accept': 'application/json',
    'X-Goog-Authenticated-User-Email': ?userEmail,
  };

  Future<Map<String, dynamic>> sendChatMessage({
    required String message,
    String? actionId,
    Map<String, dynamic>? contextData,
    String? workspaceId,
    String? userEmail,
    String surfaceId = 'flutter_surface',
  }) async {
    final uri = Uri.parse('$baseUrl/api/v1/a2ui/chat');
    final body = jsonEncode({
      'version': '1.0',
      'message': message,
      'action_id': ?actionId,
      if (actionId != null)
        'userAction': {
          'name': actionId,
          'surfaceId': surfaceId,
          'sourceComponentId': 'flutter_action_btn',
          'timestamp': DateTime.now().toUtc().toIso8601String(),
          'context': contextData ?? {},
        },
      'context_data': ?contextData,
      'workspace_id': ?workspaceId,
    });

    final res = await _client.post(uri, headers: _headers(userEmail), body: body);
    if (res.statusCode >= 200 && res.statusCode < 300) {
      return jsonDecode(res.body) as Map<String, dynamic>;
    }
    throw Exception('Chat API request failed with status: ${res.statusCode} (${res.body})');
  }

  Future<Map<String, dynamic>> getModelRouting([String? policy, String? userEmail]) async {
    final suffix = (policy != null && policy.isNotEmpty) ? '?policy=$policy' : '';
    final uri = Uri.parse('$baseUrl/api/v1/model-router$suffix');
    final res = await _client.get(uri, headers: _headers(userEmail));
    if (res.statusCode == 200) {
      return jsonDecode(res.body) as Map<String, dynamic>;
    }
    throw Exception('Failed to fetch model router matrix: ${res.statusCode}');
  }

  Future<Map<String, dynamic>> getA2UIV1Catalog([String? userEmail]) async {
    final uri = Uri.parse('$baseUrl/api/v1/a2ui/v1/catalog');
    final res = await _client.get(uri, headers: _headers(userEmail));
    if (res.statusCode == 200) {
      return jsonDecode(res.body) as Map<String, dynamic>;
    }
    throw Exception('Failed to fetch A2UI 1.0 catalog: ${res.statusCode}');
  }

  Future<List<Workspace>> listWorkspaces([String? userEmail]) async {
    final uri = Uri.parse('$baseUrl/api/v1/workspaces');
    final res = await _client.get(uri, headers: _headers(userEmail));
    if (res.statusCode == 200) {
      final List raw = jsonDecode(res.body);
      return raw.map((w) => Workspace.fromJson(w)).toList();
    }
    throw Exception('Failed to list workspaces: ${res.statusCode}');
  }

  Future<Workspace> createWorkspace({
    required String name,
    required String reportType,
    required String description,
    String? userEmail,
  }) async {
    final uri = Uri.parse('$baseUrl/api/v1/workspaces');
    final body = jsonEncode({
      'name': name,
      'report_type': reportType,
      'description': description,
    });

    final res = await _client.post(uri, headers: _headers(userEmail), body: body);
    if (res.statusCode == 201 || res.statusCode == 200) {
      return Workspace.fromJson(jsonDecode(res.body));
    }
    throw Exception('Failed to create workspace: ${res.statusCode}');
  }

  Future<GovernanceRadarReport> getGovernanceRadar(String workspaceId, [String? userEmail]) async {
    final uri = Uri.parse('$baseUrl/api/v1/governance/scorecard?workspace_id=$workspaceId');
    final res = await _client.get(uri, headers: _headers(userEmail));
    if (res.statusCode == 200) {
      return GovernanceRadarReport.fromJson(jsonDecode(res.body));
    }
    throw Exception('Failed to fetch governance scorecard: ${res.statusCode}');
  }

  Future<DeficitAttestationWaiver> signWaiver({
    required String waiverId,
    required String approverEmail,
    required String role,
    String? userEmail,
  }) async {
    final uri = Uri.parse('$baseUrl/api/v1/governance/waivers/$waiverId/sign');
    final body = jsonEncode({
      'approver_email': approverEmail,
      'role': role,
    });

    final res = await _client.post(uri, headers: _headers(userEmail), body: body);
    if (res.statusCode == 200) {
      return DeficitAttestationWaiver.fromJson(jsonDecode(res.body));
    }
    throw Exception('Failed to sign waiver: ${res.statusCode}');
  }

  Future<Map<String, dynamic>> queryAgentEngine({
    required String prompt,
    String? workspaceId,
    String? evaluationType,
    String? userEmail,
  }) async {
    final uri = Uri.parse('$baseUrl/api/v1/agent-engine/query');
    final body = jsonEncode({
      'prompt': prompt,
      'workspace_id': ?workspaceId,
      'evaluation_type': ?evaluationType,
    });

    final res = await _client.post(uri, headers: _headers(userEmail), body: body);
    if (res.statusCode == 200) {
      return jsonDecode(res.body) as Map<String, dynamic>;
    }
    throw Exception('Agent Engine query failed: ${res.statusCode}');
  }

  Uri auditBundleUri(String workspaceId) {
    final encodedId = Uri.encodeQueryComponent(workspaceId);
    final rel = '$baseUrl/api/v1/governance/audit-bundle?workspace_id=$encodedId';
    if (baseUrl.isEmpty) {
      return Uri.base.resolve(rel);
    }
    return Uri.parse(rel);
  }

  Future<String> fetchAuditBundle(String workspaceId, [String? userEmail]) async {
    final uri = Uri.parse('$baseUrl/api/v1/governance/audit-bundle?workspace_id=${Uri.encodeQueryComponent(workspaceId)}');
    final res = await _client.get(uri, headers: _headers(userEmail));
    if (res.statusCode == 200) {
      return res.body;
    }
    throw Exception('Failed to export audit bundle: ${res.statusCode}');
  }

  Future<List<Map<String, dynamic>>> listArtifacts({
    String? workspaceId,
    String? userEmail,
  }) async {
    final query = (workspaceId != null && workspaceId.isNotEmpty)
        ? '?workspace_id=${Uri.encodeQueryComponent(workspaceId)}'
        : '';
    final uri = Uri.parse('$baseUrl/api/v1/artifacts$query');
    final res = await _client.get(uri, headers: _headers(userEmail));
    if (res.statusCode == 200) {
      final raw = jsonDecode(res.body);
      if (raw is List) {
        return raw.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList();
      }
      return [];
    }
    throw Exception('Failed to list artifacts: ${res.statusCode}');
  }

  Future<Map<String, dynamic>> restoreArtifact({
    required String artifactId,
    String? workspaceId,
    String? userEmail,
  }) async {
    final uri = Uri.parse('$baseUrl/api/v1/artifacts/restore');
    final body = jsonEncode({
      'artifact_id': artifactId,
      'workspace_id': ?workspaceId,
    });
    final res = await _client.post(uri, headers: _headers(userEmail), body: body);
    if (res.statusCode == 200) {
      return jsonDecode(res.body) as Map<String, dynamic>;
    }
    throw Exception('Failed to restore artifact: ${res.statusCode}');
  }
}
