import 'dart:convert';
import 'package:http/http.dart' as http;
import '../models/workspace.dart';
import '../models/governance.dart';
import '../models/rfi_questionnaire.dart';

class AuthenticatedUser {
  final String email;
  final bool authenticated;
  final String provider;

  const AuthenticatedUser({
    required this.email,
    required this.authenticated,
    this.provider = 'cloud_iap',
  });

  factory AuthenticatedUser.fromJson(Map<String, dynamic> json) {
    final rawProvider = json['provider']?.toString().trim();
    return AuthenticatedUser(
      email: json['email']?.toString().trim() ?? '',
      authenticated: json['authenticated'] == true,
      provider: (rawProvider != null && rawProvider.isNotEmpty)
          ? rawProvider
          : 'cloud_iap',
    );
  }

  Map<String, dynamic> toJson() => {
    'email': email,
    'authenticated': authenticated,
    'provider': provider,
  };
}

class RfiIngestionResult {
  final Map<String, dynamic> progress;
  final List<RfiQuestionRow> questions;

  const RfiIngestionResult({
    required this.progress,
    required this.questions,
  });

  factory RfiIngestionResult.fromJson(Map<String, dynamic> json) {
    final rawProgress = json['progress'] is Map
        ? Map<String, dynamic>.from(json['progress'] as Map)
        : <String, dynamic>{};
    final rawQuestions = json['questions'] is List
        ? (json['questions'] as List)
            .whereType<Map>()
            .map((q) => RfiQuestionRow.fromJson(Map<String, dynamic>.from(q)))
            .toList()
        : <RfiQuestionRow>[];
    return RfiIngestionResult(
      progress: rawProgress,
      questions: List<RfiQuestionRow>.unmodifiable(rawQuestions),
    );
  }
}

class ApiService {
  final String baseUrl;
  final http.Client _client;
  final bool _ownsClient;

  ApiService({
    this.baseUrl = '',
    http.Client? client,
  })  : _client = client ?? http.Client(),
        _ownsClient = client == null;

  void dispose() {
    if (_ownsClient) {
      _client.close();
    }
  }

  Map<String, String> _headers() => const {
    'Content-Type': 'application/json',
    'Accept': 'application/json',
  };

  Future<AuthenticatedUser> getAuthenticatedUser() async {
    final uri = Uri.parse('$baseUrl/api/v1/auth/me');
    final res = await _client.get(uri, headers: _headers());
    if (res.statusCode == 200) {
      final decoded = jsonDecode(res.body);
      if (decoded is Map) {
        return AuthenticatedUser.fromJson(Map<String, dynamic>.from(decoded));
      }
      throw Exception('Invalid authenticated user payload.');
    }
    throw Exception('Failed to verify authenticated user: ${res.statusCode}');
  }

  Future<Map<String, dynamic>> sendChatMessage({
    required String message,
    String? actionId,
    Map<String, dynamic>? contextData,
    String? workspaceId,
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

    final res = await _client.post(uri, headers: _headers(), body: body);
    if (res.statusCode >= 200 && res.statusCode < 300) {
      return jsonDecode(res.body) as Map<String, dynamic>;
    }
    throw Exception('Chat API request failed with status: ${res.statusCode} (${res.body})');
  }

  Future<Map<String, dynamic>> getModelRouting([String? policy]) async {
    final suffix = (policy != null && policy.isNotEmpty)
        ? '?policy=${Uri.encodeQueryComponent(policy)}'
        : '';
    final uri = Uri.parse('$baseUrl/api/v1/model-router$suffix');
    final res = await _client.get(uri, headers: _headers());
    if (res.statusCode == 200) {
      return jsonDecode(res.body) as Map<String, dynamic>;
    }
    throw Exception('Failed to fetch model router matrix: ${res.statusCode}');
  }

  Future<Map<String, dynamic>> getA2UIV1Catalog() async {
    final uri = Uri.parse('$baseUrl/api/v1/a2ui/v1/catalog');
    final res = await _client.get(uri, headers: _headers());
    if (res.statusCode == 200) {
      return jsonDecode(res.body) as Map<String, dynamic>;
    }
    throw Exception('Failed to fetch A2UI 1.0 catalog: ${res.statusCode}');
  }

  Future<List<Workspace>> listWorkspaces() async {
    final uri = Uri.parse('$baseUrl/api/v1/workspaces');
    final res = await _client.get(uri, headers: _headers());
    if (res.statusCode == 200) {
      final raw = jsonDecode(res.body);
      if (raw is List) {
        return raw
            .whereType<Map>()
            .map((w) => Workspace.fromJson(Map<String, dynamic>.from(w)))
            .toList();
      }
      return [];
    }
    throw Exception('Failed to list workspaces: ${res.statusCode}');
  }

  Future<Workspace> createWorkspace({
    required String name,
    required String reportType,
    required String description,
  }) async {
    final uri = Uri.parse('$baseUrl/api/v1/workspaces');
    final body = jsonEncode({
      'name': name,
      'report_type': reportType,
      'description': description,
    });

    final res = await _client.post(uri, headers: _headers(), body: body);
    if (res.statusCode == 201 || res.statusCode == 200) {
      return Workspace.fromJson(jsonDecode(res.body) as Map<String, dynamic>);
    }
    throw Exception('Failed to create workspace: ${res.statusCode}');
  }

  Future<List<RfiQuestionRow>> listRfiQuestions({String? workspaceId}) async {
    final query = (workspaceId != null && workspaceId.isNotEmpty)
        ? '?workspace_id=${Uri.encodeQueryComponent(workspaceId)}'
        : '';
    final uri = Uri.parse('$baseUrl/api/v1/rfi/questions$query');
    final res = await _client.get(uri, headers: _headers());
    if (res.statusCode == 200) {
      final raw = jsonDecode(res.body);
      if (raw is List) {
        final items = raw
            .whereType<Map>()
            .map((q) => RfiQuestionRow.fromJson(Map<String, dynamic>.from(q)))
            .toList();
        return List<RfiQuestionRow>.unmodifiable(items);
      }
      return List<RfiQuestionRow>.unmodifiable(const []);
    }
    throw Exception('Failed to list RFI questions: ${res.statusCode}');
  }

  Future<RfiIngestionResult> ingestRfiQuestions({
    String? workspaceId,
    String sheetContent = '',
    String? reportName,
  }) async {
    final uri = Uri.parse('$baseUrl/api/v1/rfi/ingest');
    final body = jsonEncode({
      'sheet_content': sheetContent,
      if (workspaceId != null && workspaceId.isNotEmpty) 'workspace_id': workspaceId,
      if (reportName != null && reportName.isNotEmpty) 'report_name': reportName,
    });

    final res = await _client.post(uri, headers: _headers(), body: body);
    if (res.statusCode >= 200 && res.statusCode < 300) {
      final decoded = jsonDecode(res.body);
      if (decoded is Map) {
        return RfiIngestionResult.fromJson(Map<String, dynamic>.from(decoded));
      }
      throw Exception('Invalid RFI ingestion response.');
    }
    throw Exception('Failed to ingest RFI questions: ${res.statusCode}');
  }

  Future<RfiQuestionRow> updateRfiQuestion({
    required String questionId,
    String? assignedSme,
    String? draftResponse,
    String? offeredNatively,
    String? status,
  }) async {
    final encodedId = Uri.encodeComponent(questionId);
    final uri = Uri.parse('$baseUrl/api/v1/rfi/questions/$encodedId');
    final body = jsonEncode({
      'assigned_sme': ?assignedSme,
      'draft_response': ?draftResponse,
      'offered_natively': ?offeredNatively,
      'status': ?status,
    });

    final res = await _client.put(uri, headers: _headers(), body: body);
    if (res.statusCode == 200) {
      final decoded = jsonDecode(res.body);
      if (decoded is Map) {
        return RfiQuestionRow.fromJson(Map<String, dynamic>.from(decoded));
      }
      throw Exception('Invalid updated RFI question payload.');
    }
    throw Exception('Failed to update RFI question: ${res.statusCode}');
  }

  Future<GovernanceRadarReport> getGovernanceRadar(String workspaceId) async {
    final uri = Uri.parse(
      '$baseUrl/api/v1/governance/scorecard?workspace_id=${Uri.encodeQueryComponent(workspaceId)}',
    );
    final res = await _client.get(uri, headers: _headers());
    if (res.statusCode == 200) {
      return GovernanceRadarReport.fromJson(jsonDecode(res.body) as Map<String, dynamic>);
    }
    throw Exception('Failed to fetch governance scorecard: ${res.statusCode}');
  }

  Future<DeficitAttestationWaiver> signWaiver({
    required String waiverId,
    required String role,
  }) async {
    final encodedId = Uri.encodeComponent(waiverId);
    final uri = Uri.parse('$baseUrl/api/v1/governance/waivers/$encodedId/sign');
    final body = jsonEncode({
      'role': role,
    });

    final res = await _client.post(uri, headers: _headers(), body: body);
    if (res.statusCode == 200) {
      return DeficitAttestationWaiver.fromJson(jsonDecode(res.body) as Map<String, dynamic>);
    }
    throw Exception('Failed to sign waiver: ${res.statusCode}');
  }

  Future<Map<String, dynamic>> queryAgentEngine({
    required String prompt,
    String? workspaceId,
    String? evaluationType,
  }) async {
    final uri = Uri.parse('$baseUrl/api/v1/agent-engine/query');
    final body = jsonEncode({
      'prompt': prompt,
      'workspace_id': ?workspaceId,
      'evaluation_type': ?evaluationType,
    });

    final res = await _client.post(uri, headers: _headers(), body: body);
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

  Future<String> fetchAuditBundle(String workspaceId) async {
    final uri = Uri.parse(
      '$baseUrl/api/v1/governance/audit-bundle?workspace_id=${Uri.encodeQueryComponent(workspaceId)}',
    );
    final res = await _client.get(uri, headers: _headers());
    if (res.statusCode == 200) {
      return res.body;
    }
    throw Exception('Failed to export audit bundle: ${res.statusCode}');
  }

  Future<List<Map<String, dynamic>>> listArtifacts({String? workspaceId}) async {
    final query = (workspaceId != null && workspaceId.isNotEmpty)
        ? '?workspace_id=${Uri.encodeQueryComponent(workspaceId)}'
        : '';
    final uri = Uri.parse('$baseUrl/api/v1/artifacts$query');
    final res = await _client.get(uri, headers: _headers());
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
  }) async {
    final uri = Uri.parse('$baseUrl/api/v1/artifacts/restore');
    final body = jsonEncode({
      'artifact_id': artifactId,
      'workspace_id': ?workspaceId,
    });
    final res = await _client.post(uri, headers: _headers(), body: body);
    if (res.statusCode == 200) {
      return jsonDecode(res.body) as Map<String, dynamic>;
    }
    throw Exception('Failed to restore artifact: ${res.statusCode}');
  }
}
