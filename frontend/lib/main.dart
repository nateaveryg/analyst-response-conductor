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
  final ApiService? apiService;

  const ConductorApp({super.key, this.apiService});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'The Conductor v3 – Analyst Response Agent',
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
        // Bridge Material theme and localizations for third-party widgets
        // (PlutoGrid, flutter_markdown_plus) during Flutter 3.50 material_ui migration.
        // ignore: deprecated_member_use
        return MaterialUiCompatibilityBridge(
          child: child ?? const SizedBox.shrink(),
        );
      },
      home: ConductorMainScreen(apiService: apiService),
    );
  }
}

class ConductorMainScreen extends StatefulWidget {
  final ApiService? apiService;

  const ConductorMainScreen({super.key, this.apiService});

  @override
  State<ConductorMainScreen> createState() => _ConductorMainScreenState();
}

class _ConductorMainScreenState extends State<ConductorMainScreen> {
  static const String _rfiLoadErrorMessage =
      'Could not load RFI questions. Check your connection and try again.';

  late final ApiService _api;
  late final bool _ownsApiService;
  final TextEditingController _chatController = TextEditingController();
  final ScrollController _scrollController = ScrollController();

  AuthenticatedUser? _authenticatedUser;
  List<Workspace> _workspaces = const [];
  Workspace? _currentWorkspace;
  int _currentPhase = 1;

  bool _isInitializing = false;
  bool _isLoadingChat = false;
  bool _isLoadingRfiQuestions = false;
  bool _isIngestingRfi = false;
  bool _isLoadingRadar = false;
  bool _isLoadingArtifacts = false;

  String? _bannerError;
  VoidCallback? _bannerRetryAction;
  int _rfiRequestGeneration = 0;

  final List<Map<String, dynamic>> _chatHistory = [];
  List<RfiQuestionRow> _rfiQuestions = List<RfiQuestionRow>.unmodifiable(const []);

  @override
  void initState() {
    super.initState();
    _ownsApiService = widget.apiService == null;
    _api = widget.apiService ?? ApiService();
    _loadInitialData();
  }

  @override
  void dispose() {
    _chatController.dispose();
    _scrollController.dispose();
    if (_ownsApiService) {
      _api.dispose();
    }
    super.dispose();
  }

  void _showSnackBar(
    String message, {
    String? actionLabel,
    VoidCallback? onAction,
    Duration duration = const Duration(seconds: 4),
  }) {
    if (!mounted) return;
    final messenger = ScaffoldMessenger.maybeOf(context);
    if (messenger == null) return;
    messenger.hideCurrentSnackBar();
    messenger.showSnackBar(
      SnackBar(
        content: Text(message),
        duration: duration,
        action: (actionLabel != null && onAction != null)
            ? SnackBarAction(
                label: actionLabel,
                onPressed: onAction,
              )
            : null,
      ),
    );
  }

  Future<void> _loadInitialData() async {
    setState(() {
      _isInitializing = true;
      _bannerError = null;
      _bannerRetryAction = null;
    });

    AuthenticatedUser? user;
    String? authError;
    List<Workspace>? wsList;
    String? wsError;

    try {
      await Future.wait([
        _api.getAuthenticatedUser().then((value) {
          user = value;
        }).catchError((Object _) {
          authError = 'Could not verify Cloud IAP identity. Sign in again and try again.';
        }),
        _api.listWorkspaces().then((value) {
          wsList = value;
        }).catchError((Object _) {
          wsError = 'Could not load workspaces. Check your connection and try again.';
        }),
      ]);

      if (!mounted) return;

      final loadedWorkspaces = wsList ?? const <Workspace>[];
      final selected = loadedWorkspaces.isNotEmpty ? loadedWorkspaces.first : null;

      setState(() {
        _authenticatedUser = user;
        _workspaces = List<Workspace>.unmodifiable(loadedWorkspaces);
        _currentWorkspace = selected;
        if (selected != null) {
          _currentPhase = selected.currentPhase;
        }
        if (wsError != null) {
          _bannerError = wsError;
          _bannerRetryAction = _loadInitialData;
        } else if (authError != null) {
          _bannerError = authError;
          _bannerRetryAction = _loadInitialData;
        }
      });

      if (selected != null) {
        final initialAction = selected.currentPhase > 1 ? 'resume_workspace' : 'welcome_briefing';
        final initialPayload = selected.currentPhase > 1
            ? <String, dynamic>{
                'workspace_id': selected.id,
                'target_phase': selected.currentPhase,
              }
            : <String, dynamic>{
                'report_name': selected.reportType,
              };
        await Future.wait([
          _loadRfiQuestions(workspaceId: selected.id),
          _sendAction(initialAction, initialPayload),
        ]);
      } else if (wsError == null) {
        setState(() {
          _rfiQuestions = List<RfiQuestionRow>.unmodifiable(const []);
        });
      }
    } finally {
      if (mounted) {
        setState(() => _isInitializing = false);
      }
    }
  }

  Future<void> _loadRfiQuestions({String? workspaceId}) async {
    final requestGen = ++_rfiRequestGeneration;
    if (mounted) {
      setState(() => _isLoadingRfiQuestions = true);
    }

    try {
      final loaded = await _api.listRfiQuestions(workspaceId: workspaceId);
      if (!mounted || requestGen != _rfiRequestGeneration) return;
      setState(() {
        _rfiQuestions = List<RfiQuestionRow>.unmodifiable(loaded);
        if (_bannerError == _rfiLoadErrorMessage) {
          _bannerError = null;
          _bannerRetryAction = null;
        }
      });
    } catch (_) {
      if (!mounted || requestGen != _rfiRequestGeneration) return;
      setState(() {
        _rfiQuestions = List<RfiQuestionRow>.unmodifiable(const []);
        _bannerError = _rfiLoadErrorMessage;
        _bannerRetryAction = () => _loadRfiQuestions(workspaceId: workspaceId);
      });
    } finally {
      if (mounted && requestGen == _rfiRequestGeneration) {
        setState(() => _isLoadingRfiQuestions = false);
      }
    }
  }

  Future<void> _runRagIngestion() async {
    final ws = _currentWorkspace;
    if (ws == null) {
      _showSnackBar('Select a workspace before running RAG ingestion.');
      return;
    }
    if (!ws.canEdit) {
      _showSnackBar('This workspace is read-only. Ask an owner to run RAG ingestion.');
      return;
    }

    setState(() {
      _isIngestingRfi = true;
      if (_bannerError == _rfiLoadErrorMessage) {
        _bannerError = null;
        _bannerRetryAction = null;
      }
    });

    try {
      final result = await _api.ingestRfiQuestions(
        workspaceId: ws.id,
        reportName: ws.reportType,
        sheetContent: 'Ingest RFI questionnaire for ${ws.name} (${ws.reportType})',
      );
      if (!mounted) return;
      if (result.questions.isNotEmpty) {
        setState(() {
          _rfiQuestions = List<RfiQuestionRow>.unmodifiable(result.questions);
        });
      } else {
        await _loadRfiQuestions(workspaceId: ws.id);
      }
      if (!mounted) return;
      final count = _rfiQuestions.length;
      final qWord = count == 1 ? 'question' : 'questions';
      _showSnackBar('RAG ingestion complete. Loaded $count RFI $qWord.');
    } catch (_) {
      if (!mounted) return;
      _showSnackBar(
        'Could not run RAG ingestion. Check your connection and try again.',
        actionLabel: 'Retry',
        onAction: _runRagIngestion,
      );
    } finally {
      if (mounted) {
        setState(() => _isIngestingRfi = false);
      }
    }
  }

  Future<void> _handleRfiRowUpdated(RfiQuestionRow updatedRow) async {
    final previousQuestions = _rfiQuestions;
    final idx = previousQuestions.indexWhere((r) {
      if (updatedRow.id != null && updatedRow.id!.isNotEmpty && r.id != null && r.id!.isNotEmpty) {
        return r.id == updatedRow.id;
      }
      return r.sectionId == updatedRow.sectionId && r.worksheetTab == updatedRow.worksheetTab;
    });

    if (idx != -1) {
      final optimistic = List<RfiQuestionRow>.from(previousQuestions);
      optimistic[idx] = updatedRow;
      setState(() {
        _rfiQuestions = List<RfiQuestionRow>.unmodifiable(optimistic);
      });
    }

    final questionId = updatedRow.id?.trim() ?? '';
    if (questionId.isEmpty) {
      if (!mounted) return;
      setState(() {
        _rfiQuestions = previousQuestions;
      });
      _showSnackBar('Could not save RFI edit because the question ID is missing.');
      return;
    }

    try {
      final saved = await _api.updateRfiQuestion(
        questionId: questionId,
        assignedSme: updatedRow.assignedSme,
        draftResponse: updatedRow.draftResponse,
        offeredNatively: updatedRow.offeredNatively,
        status: updatedRow.status,
      );
      if (!mounted) return;
      final refreshed = List<RfiQuestionRow>.from(_rfiQuestions);
      final savedIdx = refreshed.indexWhere((r) {
        if (saved.id != null && saved.id!.isNotEmpty && r.id != null && r.id!.isNotEmpty) {
          return r.id == saved.id;
        }
        return r.sectionId == saved.sectionId && r.worksheetTab == saved.worksheetTab;
      });
      if (savedIdx != -1) {
        refreshed[savedIdx] = saved;
        setState(() {
          _rfiQuestions = List<RfiQuestionRow>.unmodifiable(refreshed);
        });
      }
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _rfiQuestions = previousQuestions;
      });
      _showSnackBar('Could not save RFI edit. Changes were reverted.');
      await _loadRfiQuestions(workspaceId: _currentWorkspace?.id);
    }
  }

  Future<void> _sendMessage(String text) async {
    if (text.trim().isEmpty) return;
    _chatController.clear();

    setState(() {
      _chatHistory.add({'role': 'user', 'content': text});
      _isLoadingChat = true;
    });

    try {
      final res = await _api.sendChatMessage(
        message: text,
        workspaceId: _currentWorkspace?.id,
      );
      if (!mounted) return;

      final responseText = res['response']?.toString() ?? res['response_text']?.toString() ?? '';
      final modelRouting = res['model_routing'] is Map
          ? Map<String, dynamic>.from(res['model_routing'] as Map)
          : null;
      final v1Msgs = res['a2ui_v1_messages'] is List ? res['a2ui_v1_messages'] as List : null;
      final surface = (v1Msgs != null && v1Msgs.isNotEmpty)
          ? A2UISurfaceCard.fromA2UIV1Messages(v1Msgs, modelRouting: modelRouting)
          : A2UISurfaceCard.tryParseA2UIBlock(responseText);

      setState(() {
        if (surface != null) {
          _currentPhase = surface.phase;
        }
        _chatHistory.add({
          'role': 'assistant',
          'content': responseText,
          'surface': surface,
        });
      });

      if (surface?.phase == 4 && _rfiQuestions.isEmpty && _currentWorkspace != null) {
        await _loadRfiQuestions(workspaceId: _currentWorkspace!.id);
      }
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _chatHistory.add({
          'role': 'assistant',
          'content': 'Could not reach the Conductor backend. Check your connection and try again.',
        });
      });
      _showSnackBar(
        'Could not send message. Check your connection and try again.',
        actionLabel: 'Retry',
        onAction: () => _sendMessage(text),
      );
    } finally {
      if (mounted) {
        setState(() => _isLoadingChat = false);
      }
      _scrollToBottom();
    }
  }

  Future<void> _sendAction(String actionId, Map<String, dynamic> payload) async {
    setState(() => _isLoadingChat = true);
    try {
      final res = await _api.sendChatMessage(
        message: 'Execute action $actionId',
        actionId: actionId,
        contextData: payload,
        workspaceId: _currentWorkspace?.id,
      );
      if (!mounted) return;

      final responseText = res['response']?.toString() ?? res['response_text']?.toString() ?? '';
      final modelRouting = res['model_routing'] is Map
          ? Map<String, dynamic>.from(res['model_routing'] as Map)
          : null;
      final v1Msgs = res['a2ui_v1_messages'] is List ? res['a2ui_v1_messages'] as List : null;
      final surface = (v1Msgs != null && v1Msgs.isNotEmpty)
          ? A2UISurfaceCard.fromA2UIV1Messages(v1Msgs, modelRouting: modelRouting)
          : A2UISurfaceCard.tryParseA2UIBlock(responseText);

      setState(() {
        if (surface != null) {
          _currentPhase = surface.phase;
        }
        _chatHistory.add({
          'role': 'assistant',
          'content': responseText,
          'surface': surface,
        });
      });

      final isPhase4IngestAction =
          actionId == 'generate_rfi_responses' || actionId == 'ingest_rfi_spreadsheet';
      if (isPhase4IngestAction) {
        await _loadRfiQuestions(workspaceId: _currentWorkspace?.id);
      } else if (surface?.phase == 4 &&
          _rfiQuestions.isEmpty &&
          !_isLoadingRfiQuestions &&
          _currentWorkspace != null) {
        await _loadRfiQuestions(workspaceId: _currentWorkspace!.id);
      }
    } catch (_) {
      if (!mounted) return;
      _showSnackBar(
        'Could not complete action. Check your connection and try again.',
        actionLabel: 'Retry',
        onAction: () => _sendAction(actionId, payload),
      );
    } finally {
      if (mounted) {
        setState(() => _isLoadingChat = false);
      }
      _scrollToBottom();
    }
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted && _scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 300),
          curve: Curves.easeOut,
        );
      }
    });
  }

  Future<void> _openRadarModal() async {
    final workspace = _currentWorkspace;
    if (workspace == null) {
      _showSnackBar('Select a workspace before opening the governance radar.');
      return;
    }

    setState(() => _isLoadingRadar = true);
    GovernanceRadarReport report;
    try {
      report = await _api.getGovernanceRadar(workspace.id);
    } catch (_) {
      if (!mounted) return;
      _showSnackBar(
        'Could not load governance radar. Check your connection and try again.',
        actionLabel: 'Retry',
        onAction: _openRadarModal,
      );
      return;
    } finally {
      if (mounted) {
        setState(() => _isLoadingRadar = false);
      }
    }

    if (!mounted) return;
    await showDialog<void>(
      context: context,
      builder: (ctx) => GovernanceRadarModal(
        report: report,
        isReadOnly: !workspace.canEdit,
        onSignWaiver: (wId, role) async {
          try {
            await _api.signWaiver(waiverId: wId, role: role);
            if (!mounted) return;
            if (ctx.mounted) {
              Navigator.of(ctx).pop();
            }
            _showSnackBar('Waiver signed with your verified Cloud IAP identity.');
            _openRadarModal();
          } catch (_) {
            if (!mounted) return;
            _showSnackBar('Could not sign waiver. Check your permissions and try again.');
          }
        },
        onExportAuditBundle: () => _exportAuditBundle(report),
      ),
    );
  }

  Future<void> _exportAuditBundle(GovernanceRadarReport report) async {
    final wsId = _currentWorkspace?.id ?? report.workspaceId;
    if (wsId.isEmpty) {
      _showSnackBar('Select a workspace before exporting the audit bundle.');
      return;
    }

    final bundleUri = _api.auditBundleUri(wsId);
    bool launched = false;
    try {
      launched = await launchUrl(bundleUri, webOnlyWindowName: '_blank');
    } catch (_) {
      launched = false;
    }

    if (!mounted) return;
    if (launched) {
      _showSnackBar(
        'Exporting cryptographic audit bundle (enterprise_governance_audit_bundle.md)...',
        duration: const Duration(seconds: 3),
      );
      return;
    }

    String markdown;
    try {
      markdown = await _api.fetchAuditBundle(wsId);
    } catch (_) {
      if (!mounted) return;
      _showSnackBar('Could not export audit bundle. Check your connection and try again.');
      return;
    }

    if (!mounted) return;
    await showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Cryptographic audit bundle (.md)'),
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
    bool isSubmitting = false;

    await showDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (dialogCtx, setDialogState) => AlertDialog(
          title: const Row(
            children: [
              Icon(Icons.create_new_folder_outlined, color: Color(0xFF1A73E8)),
              SizedBox(width: 8),
              Text('Create new workspace'),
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
                  enabled: !isSubmitting,
                  decoration: InputDecoration(
                    labelText: 'Workspace name *',
                    hintText: 'For example, Forrester Wave DevSecOps 2027',
                    errorText: errorText,
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(8)),
                  ),
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: reportTypeController,
                  enabled: !isSubmitting,
                  decoration: InputDecoration(
                    labelText: 'Analyst report type',
                    hintText: 'Gartner MQ, Forrester Wave, or IDC MarketScape',
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(8)),
                  ),
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: descController,
                  maxLines: 3,
                  enabled: !isSubmitting,
                  decoration: InputDecoration(
                    labelText: 'Scope and description',
                    hintText: 'Evaluation scope, target products, and deadlines...',
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(8)),
                  ),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: isSubmitting ? null : () => Navigator.of(dialogCtx).pop(),
              child: const Text('Cancel'),
            ),
            ElevatedButton(
              style: ElevatedButton.styleFrom(
                backgroundColor: const Color(0xFF1A73E8),
                foregroundColor: Colors.white,
              ),
              onPressed: isSubmitting
                  ? null
                  : () async {
                      final name = nameController.text.trim();
                      if (name.isEmpty) {
                        setDialogState(() => errorText = 'Workspace name is required.');
                        return;
                      }
                      final reportType = reportTypeController.text.trim().isEmpty
                          ? 'Analyst Evaluation 2026'
                          : reportTypeController.text.trim();
                      final desc = descController.text.trim();

                      setDialogState(() {
                        isSubmitting = true;
                        errorText = null;
                      });

                      try {
                        final created = await _api.createWorkspace(
                          name: name,
                          reportType: reportType,
                          description: desc,
                        );
                        if (!dialogCtx.mounted) return;
                        Navigator.of(dialogCtx).pop();
                        if (!mounted) return;
                        setState(() {
                          _workspaces = List<Workspace>.unmodifiable([..._workspaces, created]);
                          _currentWorkspace = created;
                          _currentPhase = created.currentPhase;
                          _bannerError = null;
                          _bannerRetryAction = null;
                          _rfiQuestions = List<RfiQuestionRow>.unmodifiable(const []);
                        });
                        _showSnackBar('Created and selected workspace "${created.name}".');
                        await Future.wait([
                          _loadRfiQuestions(workspaceId: created.id),
                          _sendAction('welcome_briefing', {'report_name': created.reportType}),
                        ]);
                      } catch (_) {
                        if (dialogCtx.mounted) {
                          setDialogState(() {
                            errorText = 'Could not create workspace. Check your connection and try again.';
                          });
                        }
                      } finally {
                        if (dialogCtx.mounted) {
                          setDialogState(() => isSubmitting = false);
                        }
                      }
                    },
              child: Text(isSubmitting ? 'Creating...' : 'Create workspace'),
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
    setState(() => _isLoadingArtifacts = true);
    List<Map<String, dynamic>> artifacts = [];
    try {
      artifacts = await _api.listArtifacts(workspaceId: _currentWorkspace?.id);
    } catch (_) {
      if (!mounted) return;
      _showSnackBar(
        'Could not load saved artifacts. Check your connection and try again.',
        actionLabel: 'Retry',
        onAction: _openSavedArtifactsDialog,
      );
      return;
    } finally {
      if (mounted) {
        setState(() => _isLoadingArtifacts = false);
      }
    }

    if (!mounted) return;
    final screenWidth = MediaQuery.of(context).size.width;
    final dialogWidth = screenWidth < 720 ? screenWidth - 48 : 640.0;

    await showDialog<void>(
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
                      'Saved workspace artifacts',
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
                          final title = art['title']?.toString() ?? 'Untitled artifact';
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
                                              style: const TextStyle(
                                                fontSize: 10,
                                                color: Color(0xFF1A73E8),
                                                fontWeight: FontWeight.w600,
                                              ),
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
                                      } catch (_) {
                                        if (!mounted) return;
                                        _showSnackBar('Could not restore artifact. Try again.');
                                        return;
                                      }
                                    }
                                    if (!mounted) return;
                                    setState(() => _currentPhase = targetPhase);
                                    if (targetPhase == 4 && _currentWorkspace != null) {
                                      _loadRfiQuestions(workspaceId: _currentWorkspace!.id);
                                    }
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
                    label: const Text('Open Phase 4 RFI grid'),
                    onPressed: () {
                      Navigator.of(ctx).pop();
                      setState(() => _currentPhase = 4);
                      if (_currentWorkspace != null) {
                        _loadRfiQuestions(workspaceId: _currentWorkspace!.id);
                      }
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

  Widget _buildStatusIndicators() {
    final bool showActivityBar =
        !_isInitializing && (_isLoadingChat || _isLoadingRadar || _isLoadingArtifacts);

    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        if (_isInitializing)
          Container(
            width: double.infinity,
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
            decoration: const BoxDecoration(
              color: Color(0xFFEFF6FF),
              border: Border(
                bottom: BorderSide(color: Color(0xFFBFDBFE)),
              ),
            ),
            child: const Row(
              children: [
                SizedBox(
                  width: 14,
                  height: 14,
                  child: CircularProgressIndicator(strokeWidth: 2),
                ),
                SizedBox(width: 10),
                Text(
                  'Loading workspaces...',
                  style: TextStyle(fontSize: 12, color: Color(0xFF1E40AF), fontWeight: FontWeight.w500),
                ),
              ],
            ),
          ),
        if (showActivityBar) const LinearProgressIndicator(minHeight: 2),
        if (_bannerError != null)
          Container(
            width: double.infinity,
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
            decoration: const BoxDecoration(
              color: Color(0xFFFEF2F2),
              border: Border(
                bottom: BorderSide(color: Color(0xFFFECACA)),
              ),
            ),
            child: Row(
              children: [
                const Icon(Icons.error_outline, size: 18, color: Color(0xFFB91C1C)),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    _bannerError!,
                    style: const TextStyle(fontSize: 12, color: Color(0xFF991B1B)),
                  ),
                ),
                if (_bannerRetryAction != null)
                  TextButton(
                    onPressed: _bannerRetryAction,
                    child: const Text('Retry'),
                  ),
                IconButton(
                  tooltip: 'Dismiss',
                  icon: const Icon(Icons.close, size: 16, color: Color(0xFF991B1B)),
                  onPressed: () {
                    setState(() {
                      _bannerError = null;
                      _bannerRetryAction = null;
                    });
                  },
                ),
              ],
            ),
          ),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    final bool isWorkspaceReadOnly = !(_currentWorkspace?.canEdit ?? false);

    return Scaffold(
      backgroundColor: const Color(0xFFF8FAFC),
      body: Column(
        children: [
          // Header bar
          WorkspaceHeader(
            workspaces: _workspaces,
            selectedWorkspace: _currentWorkspace,
            authenticatedUserEmail: _authenticatedUser?.email,
            isLoadingWorkspaces: _isInitializing,
            onWorkspaceSelected: (ws) {
              setState(() {
                _currentWorkspace = ws;
                _currentPhase = ws.currentPhase;
                _bannerError = null;
                _bannerRetryAction = null;
                _rfiQuestions = List<RfiQuestionRow>.unmodifiable(const []);
              });
              _loadRfiQuestions(workspaceId: ws.id);
              _sendAction('resume_workspace', {'workspace_id': ws.id});
            },
            onNewWorkspace: _openCreateWorkspaceDialog,
            onOpenRadar: _openRadarModal,
            onOpenArtifacts: _openSavedArtifactsDialog,
          ),

          // Journey stepper
          JourneyStepper(
            currentPhase: _currentPhase,
            onPhaseSelected: (phase) {
              setState(() => _currentPhase = phase);
              if (phase == 4 && _currentWorkspace != null) {
                _loadRfiQuestions(workspaceId: _currentWorkspace!.id);
              }
              _sendAction('jump_to_phase', {'target_phase': phase});
            },
          ),

          // Non-blocking loading and error status banners
          _buildStatusIndicators(),

          // Main chat and interactive surface view
          Expanded(
            child: Row(
              children: [
                // Chat and interactive form area
                Expanded(
                  flex: _currentPhase == 4 ? 2 : 3,
                  child: Column(
                    children: [
                      Expanded(
                        child: _chatHistory.isEmpty && !_isInitializing
                            ? const Center(
                                child: Text(
                                  'Select a workspace or send a message to get started.',
                                  style: TextStyle(fontSize: 13, color: Color(0xFF64748B)),
                                ),
                              )
                            : ListView.builder(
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
                                      isReadOnly: isWorkspaceReadOnly,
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
                                        item['content']?.toString() ?? '',
                                        style: TextStyle(color: isUser ? Colors.white : Colors.black87),
                                      ),
                                    ),
                                  );
                                },
                              ),
                      ),

                      // Input bar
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
                                  hintText: 'Ask the Conductor agent or enter a prompt...',
                                  border: OutlineInputBorder(borderRadius: BorderRadius.circular(24)),
                                  contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                                ),
                                onSubmitted: _sendMessage,
                              ),
                            ),
                            const SizedBox(width: 8),
                            IconButton(
                              icon: _isLoadingChat
                                  ? const SizedBox(
                                      width: 20,
                                      height: 20,
                                      child: CircularProgressIndicator(strokeWidth: 2),
                                    )
                                  : const Icon(Icons.send, color: Color(0xFF1A73E8)),
                              onPressed: _isLoadingChat ? null : () => _sendMessage(_chatController.text),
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
                        isReadOnly: isWorkspaceReadOnly,
                        isLoading: _isLoadingRfiQuestions,
                        isIngesting: _isIngestingRfi,
                        onRunRagIngestion: _currentWorkspace != null ? _runRagIngestion : null,
                        onRowUpdated: _handleRfiRowUpdated,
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
