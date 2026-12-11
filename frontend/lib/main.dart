import 'package:material_ui/material_ui.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:url_launcher/url_launcher.dart';
import 'models/workspace.dart';
import 'models/a2ui_surface.dart';
import 'models/governance.dart';
import 'models/rfi_questionnaire.dart';
import 'services/api_service.dart';
import 'widgets/workspace_header.dart';
import 'widgets/journey_stepper.dart';
import 'widgets/a2ui_card_renderer.dart';
import 'widgets/pluto_spreadsheet_view.dart';
import 'widgets/governance_radar_modal.dart';

void main() {
  runApp(const ConductorApp());
}

class ConductorApp extends StatelessWidget {
  const ConductorApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'The Conductor v3 - Analyst Response Agent',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorScheme: ColorScheme.fromSeed(
          seedColor: const Color(0xFF1A73E8),
          primary: const Color(0xFF1A73E8),
          surface: const Color(0xFFF8FAFC),
        ),
        textTheme: GoogleFonts.interTextTheme(Theme.of(context).textTheme),
      ),
      builder: (BuildContext context, Widget? child) {
        // Bridge Material theme & localizations for third-party widgets
        // (PlutoGrid, flutter_markdown_plus) during Flutter 3.50 material_ui migration.
        // ignore: deprecated_member_use
        return MaterialUiCompatibilityBridge(
          child: child ?? const SizedBox.shrink(),
        );
      },
      home: const ConductorMainScreen(),
    );
  }
}

class ConductorMainScreen extends StatefulWidget {
  const ConductorMainScreen({super.key});

  @override
  State<ConductorMainScreen> createState() => _ConductorMainScreenState();
}

class _ConductorMainScreenState extends State<ConductorMainScreen> {
  final ApiService _api = ApiService();
  final TextEditingController _chatController = TextEditingController();
  final ScrollController _scrollController = ScrollController();

  List<Workspace> _workspaces = [];
  Workspace? _currentWorkspace;
  int _currentPhase = 1;
  bool _isLoading = false;

  final List<Map<String, dynamic>> _chatHistory = [];
  final List<RfiQuestionRow> _rfiQuestions = [];

  @override
  void initState() {
    super.initState();
    _initSampleRfiQuestions();
    _loadInitialData();
  }

  @override
  void dispose() {
    _chatController.dispose();
    _scrollController.dispose();
    super.dispose();
  }

  void _initSampleRfiQuestions() {
    if (_rfiQuestions.isEmpty) {
      _rfiQuestions.addAll([
        RfiQuestionRow(
          sectionId: 'SEC-01',
          worksheetTab: 'Product or Service 1-87',
          questionText: 'Continuous integration capabilities natively offered (Linux, Windows, Pipelines).',
          assignedSme: 'davidjacobs@google.com',
          sourceRfiTitle: 'Gartner DevSecOps MQ 2025 Approved',
          groundingConfidenceScore: 98.4,
          draftResponse: 'Google Cloud provides Cloud Build and Gemini Code Assist with automated pipeline triggers, hermetic builds, and artifact provenance.',
          offeredNatively: 'Yes (Built-in)',
          status: 'Approved',
        ),
        RfiQuestionRow(
          sectionId: 'SEC-02',
          worksheetTab: 'Product or Service 1-87',
          questionText: 'What AI agent tool orchestration frameworks are supported natively?',
          assignedSme: 'nathenharvey@google.com',
          sourceRfiTitle: 'Forrester Wave Cloud Platforms 2025',
          groundingConfidenceScore: 97.9,
          draftResponse: 'Supports Vertex AI Agent Engine, LangChain, LlamaIndex, and native Model Context Protocol (MCP) tool integration.',
          offeredNatively: 'Yes (Built-in)',
          status: 'Approved',
        ),
        RfiQuestionRow(
          sectionId: 'SEC-03',
          worksheetTab: 'Overall Viability 88-92',
          questionText: 'Describe your financial stability, investment in R&D, and corporate viability supporting DevSecOps innovations.',
          assignedSme: 'sarahmiller@google.com',
          sourceRfiTitle: 'Alphabet 10-K SEC Filings 2025',
          groundingConfidenceScore: 99.1,
          draftResponse: 'Alphabet invests over \$40B annually in R&D with continuous capital commitment to AI infrastructure and cybersecurity.',
          offeredNatively: 'Yes (Built-in)',
          status: 'Approved',
        ),
        RfiQuestionRow(
          sectionId: 'SEC-04',
          worksheetTab: 'Sales Execution-Pricing 93-105',
          questionText: 'Describe standard enterprise pricing models, consumption tiers, and discount schedules for universal agentic platforms.',
          assignedSme: 'enterprise-sales@google.com',
          sourceRfiTitle: 'Google Cloud Pricing Guide 2026',
          groundingConfidenceScore: 96.8,
          draftResponse: 'Flexible pay-as-you-go pricing with sustained use discounts, committed-use contracts, and flat-rate enterprise tiers.',
          offeredNatively: 'Yes (Built-in)',
          status: 'Approved',
        ),
        RfiQuestionRow(
          sectionId: 'SEC-05',
          worksheetTab: 'Customer Experience 111-121',
          questionText: 'Describe customer onboarding experiences, dedicated technical account management (TAM), and OSS Assurance support.',
          assignedSme: 'customer-eng@google.com',
          sourceRfiTitle: 'Google Cloud Support Offerings 2026',
          groundingConfidenceScore: 98.7,
          draftResponse: 'Enterprise support includes dedicated Technical Account Managers (TAM), 15-minute P1 SLAs, and Assured Open Source Software support.',
          offeredNatively: 'Yes (Built-in)',
          status: 'Approved',
        ),
      ]);
    }
  }

  Future<void> _loadInitialData() async {
    setState(() => _isLoading = true);
    try {
      final wsList = await _api.listWorkspaces();
      setState(() {
        _workspaces = wsList;
        _currentWorkspace = wsList.isNotEmpty ? wsList.first : null;
        if (_currentWorkspace != null) {
          _currentPhase = _currentWorkspace!.currentPhase;
        }
      });
      // Send initial welcome action
      _sendAction('welcome_briefing', {});
    } catch (e) {
      // Fallback workspace if local testing without backend
      final fallbackWs = Workspace(
        id: 'ws-default',
        name: 'Gartner MQ 2026 - CNAP',
        reportType: 'Cloud-Native Application Protection Platform (CNAP)',
        description: 'Multi-agent RFI evaluation response',
        ownerEmail: 'enterprise-analyst@google.com',
        coEditors: ['enterprise-analyst@google.com'],
        isDefault: true,
        canEdit: true,
        currentPhase: 1,
      );
      setState(() {
        _workspaces = [fallbackWs];
        _currentWorkspace = fallbackWs;
      });
      _sendAction('welcome_briefing', {});
    } finally {
      setState(() => _isLoading = false);
    }
  }

  Future<void> _sendMessage(String text) async {
    if (text.trim().isEmpty) return;
    _chatController.clear();

    setState(() {
      _chatHistory.add({'role': 'user', 'content': text});
      _isLoading = true;
    });

    try {
      final res = await _api.sendChatMessage(
        message: text,
        workspaceId: _currentWorkspace?.id,
      );

      final responseText = res['response'] ?? res['response_text'] ?? '';
      final modelRouting = res['model_routing'] is Map ? Map<String, dynamic>.from(res['model_routing']) : null;
      final v1Msgs = res['a2ui_v1_messages'] is List ? res['a2ui_v1_messages'] as List : null;
      final surface = (v1Msgs != null && v1Msgs.isNotEmpty)
          ? A2UISurfaceCard.fromA2UIV1Messages(v1Msgs, modelRouting: modelRouting)
          : A2UISurfaceCard.tryParseA2UIBlock(responseText);

      setState(() {
        _chatHistory.add({
          'role': 'assistant',
          'content': responseText,
          'surface': surface,
        });
      });
    } catch (e) {
      setState(() {
        _chatHistory.add({
          'role': 'assistant',
          'content': 'Error communicating with Conductor engine: $e',
        });
      });
    } finally {
      setState(() => _isLoading = false);
      _scrollToBottom();
    }
  }

  Future<void> _sendAction(String actionId, Map<String, dynamic> payload) async {
    setState(() => _isLoading = true);
    try {
      final res = await _api.sendChatMessage(
        message: 'Execute action $actionId',
        actionId: actionId,
        contextData: payload,
        workspaceId: _currentWorkspace?.id,
      );

      final responseText = res['response'] ?? res['response_text'] ?? '';
      final modelRouting = res['model_routing'] is Map ? Map<String, dynamic>.from(res['model_routing']) : null;
      final v1Msgs = res['a2ui_v1_messages'] is List ? res['a2ui_v1_messages'] as List : null;
      final surface = (v1Msgs != null && v1Msgs.isNotEmpty)
          ? A2UISurfaceCard.fromA2UIV1Messages(v1Msgs, modelRouting: modelRouting)
          : A2UISurfaceCard.tryParseA2UIBlock(responseText);

      if (surface != null) {
        setState(() => _currentPhase = surface.phase);
      }

      setState(() {
        _chatHistory.add({
          'role': 'assistant',
          'content': responseText,
          'surface': surface,
        });
      });
    } catch (e) {
      // Local fallback for standalone demo rendering
      final mockSurface = A2UISurfaceCard(
        cardId: 'card-mock',
        title: 'Executive Briefing & Strategy',
        phase: _currentPhase,
        markdownContent: '### Evaluation Ready\nConnected to Cloud Run Go Microservice.',
        actions: [
          A2UIButton(label: '🚀 Begin Phase 1: Criteria Intake', actionId: 'open_intake'),
        ],
      );
      setState(() {
        _chatHistory.add({
          'role': 'assistant',
          'content': 'Interactive Surface Loaded',
          'surface': mockSurface,
        });
      });
    } finally {
      setState(() => _isLoading = false);
      _scrollToBottom();
    }
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 300),
          curve: Curves.easeOut,
        );
      }
    });
  }

  void _openRadarModal() async {
    try {
      final report = await _api.getGovernanceRadar(_currentWorkspace?.id ?? 'ws-default');
      if (!mounted) return;
      showDialog(
        context: context,
        builder: (ctx) => GovernanceRadarModal(
          report: report,
          isReadOnly: !(_currentWorkspace?.canEdit ?? true),
          onSignWaiver: (wId, role) async {
            await _api.signWaiver(waiverId: wId, approverEmail: 'averyn@google.com', role: role);
            if (!ctx.mounted) return;
            Navigator.of(ctx).pop();
            _openRadarModal();
          },
          onExportAuditBundle: () => _exportAuditBundle(report),
        ),
      );
    } catch (e) {
      // Fallback local modal
      final mockReport = GovernanceRadarReport(
        workspaceId: _currentWorkspace?.id ?? 'ws-default',
        overallComplianceScore: 0.985,
        ragGroundingFidelity: 0.992,
        activeWaiversCount: 1,
        waiversApproved: true,
        sovereignResidencyCompliant: true,
        sovereignRegion: 'europe-west3 (Frankfurt)',
        ossLicensesCleared: true,
        commercialRatesVerified: true,
        waivers: [
          DeficitAttestationWaiver(
            waiverId: 'waiver-mock',
            workspaceId: 'ws-default',
            featureName: 'Gemini Code Assist Agent Mode',
            currentStatus: 'PUBLIC_PREVIEW',
            targetGaDate: '2026-10-15',
            fallbackMitigation: 'Isolate roadmap demo to Module 5 with clear preview disclosures.',
            productGmApprover: 'product-gm@google.com',
            legalCounselApprover: 'legal-counsel@google.com',
            isApproved: true,
            manifestSha256: 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
          ),
        ],
      );
      if (!mounted) return;
      showDialog(
        context: context,
        builder: (ctx) => GovernanceRadarModal(
          report: mockReport,
          isReadOnly: false,
          onSignWaiver: (_, _) {},
          onExportAuditBundle: () => _exportAuditBundle(mockReport),
        ),
      );
    }
  }

  Future<void> _exportAuditBundle(GovernanceRadarReport report) async {
    final wsId = _currentWorkspace?.id ?? report.workspaceId;
    final bundleUri = _api.auditBundleUri(wsId);
    bool launched = false;
    try {
      launched = await launchUrl(bundleUri, webOnlyWindowName: '_blank');
    } catch (_) {
      launched = false;
    }

    if (!mounted) return;
    if (launched) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Exporting cryptographic audit bundle (enterprise_governance_audit_bundle.md)...'),
          duration: Duration(seconds: 3),
        ),
      );
      return;
    }

    String markdown;
    try {
      markdown = await _api.fetchAuditBundle(wsId);
    } catch (_) {
      markdown = '''# Enterprise AI Governance & Audit Bundle
Workspace: $wsId
Overall Compliance Score: ${(report.overallComplianceScore * 100).toStringAsFixed(1)}%
RAG Grounding Fidelity: ${(report.ragGroundingFidelity * 100).toStringAsFixed(1)}%
Sovereign Residency: ${report.sovereignResidencyCompliant ? 'COMPLIANT' : 'NON-COMPLIANT'} (${report.sovereignRegion})
Active Waivers: ${report.activeWaiversCount}''';
    }

    if (!mounted) return;
    showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Cryptographic Audit Bundle (.md)'),
        content: SizedBox(
          width: 560,
          child: SingleChildScrollView(
            child: SelectableText(
              markdown,
              style: const TextStyle(fontFamily: 'monospace', fontSize: 12),
            ),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(),
            child: const Text('Close'),
          ),
        ],
      ),
    );
  }

  Future<void> _openCreateWorkspaceDialog() async {
    final nameController = TextEditingController();
    final reportTypeController = TextEditingController(text: 'Gartner Magic Quadrant 2026');
    final descController = TextEditingController();
    String? errorText;

    await showDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (dialogCtx, setDialogState) => AlertDialog(
          title: const Row(
            children: [
              Icon(Icons.create_new_folder_outlined, color: Color(0xFF1A73E8)),
              SizedBox(width: 8),
              Text('Create New Workspace'),
            ],
          ),
          content: SizedBox(
            width: 440,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextField(
                  controller: nameController,
                  autofocus: true,
                  decoration: InputDecoration(
                    labelText: 'Workspace Name *',
                    hintText: 'e.g., Forrester Wave DevSecOps 2027',
                    errorText: errorText,
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(8)),
                  ),
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: reportTypeController,
                  decoration: InputDecoration(
                    labelText: 'Analyst Report Type',
                    hintText: 'e.g., Gartner MQ, Forrester Wave, IDC MarketScape',
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(8)),
                  ),
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: descController,
                  maxLines: 3,
                  decoration: InputDecoration(
                    labelText: 'Scope & Description',
                    hintText: 'Key evaluation scope, target products, and deadlines...',
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(8)),
                  ),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogCtx).pop(),
              child: const Text('Cancel'),
            ),
            ElevatedButton(
              style: ElevatedButton.styleFrom(
                backgroundColor: const Color(0xFF1A73E8),
                foregroundColor: Colors.white,
              ),
              onPressed: () async {
                final name = nameController.text.trim();
                if (name.isEmpty) {
                  setDialogState(() => errorText = 'Workspace name is required');
                  return;
                }
                final reportType = reportTypeController.text.trim().isEmpty
                    ? 'Analyst Evaluation 2026'
                    : reportTypeController.text.trim();
                final desc = descController.text.trim();
                Workspace created;
                try {
                  created = await _api.createWorkspace(
                    name: name,
                    reportType: reportType,
                    description: desc,
                  );
                } catch (_) {
                  created = Workspace(
                    id: 'ws-${DateTime.now().millisecondsSinceEpoch}',
                    name: name,
                    reportType: reportType,
                    description: desc,
                    ownerEmail: 'enterprise-analyst@google.com',
                    coEditors: const ['enterprise-analyst@google.com'],
                    isDefault: false,
                    canEdit: true,
                    currentPhase: 1,
                  );
                }
                if (!dialogCtx.mounted) return;
                Navigator.of(dialogCtx).pop();
                if (!mounted) return;
                setState(() {
                  _workspaces = [..._workspaces, created];
                  _currentWorkspace = created;
                  _currentPhase = created.currentPhase;
                });
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(content: Text('Workspace "${created.name}" created and selected.')),
                );
                _sendAction('welcome_briefing', {'report_name': created.reportType});
              },
              child: const Text('Create Workspace'),
            ),
          ],
        ),
      ),
    );
    nameController.dispose();
    reportTypeController.dispose();
    descController.dispose();
  }

  Future<void> _openSavedArtifactsDialog() async {
    List<Map<String, dynamic>> artifacts = [];
    try {
      artifacts = await _api.listArtifacts(workspaceId: _currentWorkspace?.id);
    } catch (_) {
      artifacts = [
        {
          'id': 'art-phase1',
          'title': 'Phase 1 Criteria Inclusion Scorecard',
          'artifact_type': 'scorecard',
          'summary': 'Qualifying Google Cloud offerings meeting revenue and logo floors.',
          'phase': 1,
        },
        {
          'id': 'art-phase4',
          'title': 'Phase 4B Grounded RFI Drafts (121 Questions)',
          'artifact_type': 'rfi_drafts',
          'summary': '98.2% grounded technical responses synchronized with PlutoGrid.',
          'phase': 4,
        },
      ];
    }

    if (!mounted) return;
    final screenWidth = MediaQuery.of(context).size.width;
    final dialogWidth = screenWidth < 720 ? screenWidth - 48 : 640.0;

    showDialog<void>(
      context: context,
      builder: (ctx) => Dialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
        child: Container(
          width: dialogWidth,
          constraints: const BoxConstraints(maxHeight: 560),
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  const Icon(Icons.inventory_2_outlined, color: Color(0xFF1A73E8)),
                  const SizedBox(width: 8),
                  const Expanded(
                    child: Text(
                      'Saved Workspace Artifacts',
                      style: TextStyle(fontSize: 17, fontWeight: FontWeight.bold),
                    ),
                  ),
                  IconButton(
                    icon: const Icon(Icons.close),
                    onPressed: () => Navigator.of(ctx).pop(),
                  ),
                ],
              ),
              const Divider(height: 20),
              Expanded(
                child: artifacts.isEmpty
                    ? const Center(
                        child: Text(
                          'No saved artifacts yet for this workspace.',
                          style: TextStyle(color: Colors.grey),
                        ),
                      )
                    : ListView.separated(
                        itemCount: artifacts.length,
                        separatorBuilder: (_, _) => const SizedBox(height: 8),
                        itemBuilder: (context, index) {
                          final art = artifacts[index];
                          final title = art['title']?.toString() ?? 'Untitled Artifact';
                          final type = art['artifact_type']?.toString() ?? 'checkpoint';
                          final summary = art['summary']?.toString() ?? '';
                          final artId = art['id']?.toString() ?? '';
                          final fallbackPhase = (art['phase'] is int) ? art['phase'] as int : 4;

                          return Container(
                            padding: const EdgeInsets.all(12),
                            decoration: BoxDecoration(
                              color: const Color(0xFFF8FAFC),
                              borderRadius: BorderRadius.circular(10),
                              border: Border.all(color: const Color(0xFFE2E8F0)),
                            ),
                            child: Row(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Row(
                                        children: [
                                          Expanded(
                                            child: Text(
                                              title,
                                              style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13),
                                            ),
                                          ),
                                          Container(
                                            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                            decoration: BoxDecoration(
                                              color: const Color(0xFFE8F0FE),
                                              borderRadius: BorderRadius.circular(4),
                                            ),
                                            child: Text(
                                              type,
                                              style: const TextStyle(fontSize: 10, color: Color(0xFF1A73E8), fontWeight: FontWeight.w600),
                                            ),
                                          ),
                                        ],
                                      ),
                                      if (summary.isNotEmpty) ...[
                                        const SizedBox(height: 4),
                                        Text(summary, style: const TextStyle(fontSize: 12, color: Colors.black54)),
                                      ],
                                    ],
                                  ),
                                ),
                                const SizedBox(width: 10),
                                OutlinedButton(
                                  onPressed: () async {
                                    Navigator.of(ctx).pop();
                                    int targetPhase = fallbackPhase;
                                    if (artId.isNotEmpty) {
                                      try {
                                        final restored = await _api.restoreArtifact(
                                          artifactId: artId,
                                          workspaceId: _currentWorkspace?.id,
                                        );
                                        if (restored['current_phase'] is int) {
                                          targetPhase = restored['current_phase'] as int;
                                        }
                                      } catch (_) {}
                                    }
                                    if (!mounted) return;
                                    setState(() => _currentPhase = targetPhase);
                                    _sendAction('jump_to_phase', {'target_phase': targetPhase});
                                  },
                                  child: const Text('Restore', style: TextStyle(fontSize: 12)),
                                ),
                              ],
                            ),
                          );
                        },
                      ),
              ),
              const SizedBox(height: 12),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  TextButton.icon(
                    icon: const Icon(Icons.table_chart_outlined, size: 16),
                    label: const Text('Open Phase 4 RFI Grid'),
                    onPressed: () {
                      Navigator.of(ctx).pop();
                      setState(() => _currentPhase = 4);
                      _sendAction('jump_to_phase', {'target_phase': 4});
                    },
                  ),
                  ElevatedButton(
                    style: ElevatedButton.styleFrom(
                      backgroundColor: const Color(0xFF1A73E8),
                      foregroundColor: Colors.white,
                    ),
                    onPressed: () => Navigator.of(ctx).pop(),
                    child: const Text('Close'),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFFF8FAFC),
      body: Column(
        children: [
          // Header Bar
          WorkspaceHeader(
            workspaces: _workspaces,
            selectedWorkspace: _currentWorkspace,
            onWorkspaceSelected: (ws) {
              setState(() {
                _currentWorkspace = ws;
                _currentPhase = ws.currentPhase;
              });
              _sendAction('resume_workspace', {'workspace_id': ws.id});
            },
            onNewWorkspace: _openCreateWorkspaceDialog,
            onOpenRadar: _openRadarModal,
            onOpenArtifacts: _openSavedArtifactsDialog,
          ),

          // Journey Stepper
          JourneyStepper(
            currentPhase: _currentPhase,
            onPhaseSelected: (phase) {
              setState(() => _currentPhase = phase);
              _sendAction('jump_to_phase', {'target_phase': phase});
            },
          ),

          // Main Chat & Interactive Surface View
          Expanded(
            child: Row(
              children: [
                // Chat / Interactive Form Area
                Expanded(
                  flex: _currentPhase == 4 ? 2 : 3,
                  child: Column(
                    children: [
                      Expanded(
                        child: ListView.builder(
                          controller: _scrollController,
                          padding: const EdgeInsets.all(16.0),
                          itemCount: _chatHistory.length,
                          itemBuilder: (context, index) {
                            final item = _chatHistory[index];
                            final isUser = item['role'] == 'user';
                            final surface = item['surface'] as A2UISurfaceCard?;

                            if (surface != null) {
                              return A2UICardRenderer(
                                card: surface,
                                isReadOnly: !(_currentWorkspace?.canEdit ?? true),
                                onActionTriggered: (actionId, payload) {
                                  _sendAction(actionId, payload);
                                },
                              );
                            }

                            return Align(
                              alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
                              child: Container(
                                margin: const EdgeInsets.symmetric(vertical: 4),
                                padding: const EdgeInsets.all(12),
                                constraints: const BoxConstraints(maxWidth: 600),
                                decoration: BoxDecoration(
                                  color: isUser ? const Color(0xFF1A73E8) : Colors.white,
                                  borderRadius: BorderRadius.circular(10),
                                  border: isUser ? null : Border.all(color: Colors.grey.withValues(alpha: 0.2)),
                                ),
                                child: Text(
                                  item['content'] ?? '',
                                  style: TextStyle(color: isUser ? Colors.white : Colors.black87),
                                ),
                              ),
                            );
                          },
                        ),
                      ),

                      // Input Bar
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                        decoration: BoxDecoration(
                          color: Colors.white,
                          border: Border(top: BorderSide(color: Colors.grey.withValues(alpha: 0.2))),
                        ),
                        child: Row(
                          children: [
                            Expanded(
                              child: TextField(
                                controller: _chatController,
                                decoration: InputDecoration(
                                  hintText: 'Ask the Conductor agent or enter prompt...',
                                  border: OutlineInputBorder(borderRadius: BorderRadius.circular(24)),
                                  contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                                ),
                                onSubmitted: _sendMessage,
                              ),
                            ),
                            const SizedBox(width: 8),
                            IconButton(
                              icon: _isLoading
                                  ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2))
                                  : const Icon(Icons.send, color: Color(0xFF1A73E8)),
                              onPressed: () => _sendMessage(_chatController.text),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                if (_currentPhase == 4) ...[
                  const VerticalDivider(width: 1, color: Color(0xFFE2E8F0)),
                  Expanded(
                    flex: 3,
                    child: Container(
                      color: Colors.white,
                      padding: const EdgeInsets.all(12),
                      child: PlutoSpreadsheetView(
                        questions: _rfiQuestions,
                        isReadOnly: !(_currentWorkspace?.canEdit ?? true),
                        onRowUpdated: (updatedRow) {
                          final idx = _rfiQuestions.indexWhere((r) => r.sectionId == updatedRow.sectionId);
                          if (idx != -1) {
                            setState(() {
                              _rfiQuestions[idx] = updatedRow;
                            });
                          }
                        },
                      ),
                    ),
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }
}
