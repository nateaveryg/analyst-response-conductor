import 'package:material_ui/material_ui.dart';
import 'package:pluto_grid/pluto_grid.dart';
import '../models/rfi_questionnaire.dart';

/// Formats a confidence value (either 0..1 ratio or 0..100 percentage) cleanly as `98.4%`.
String formatConfidencePercent(dynamic rawValue) {
  double? numeric;
  if (rawValue is num) {
    numeric = rawValue.toDouble();
  } else if (rawValue != null) {
    numeric = double.tryParse(rawValue.toString().replaceAll('%', '').trim());
  }
  if (numeric == null || numeric.isNaN || numeric.isInfinite) {
    return '0.0%';
  }
  final normalized = (numeric > 0 && numeric <= 1.0) ? numeric * 100.0 : numeric;
  final clamped = normalized.clamp(0.0, 100.0);
  return '${clamped.toStringAsFixed(1)}%';
}

class PlutoSpreadsheetView extends StatefulWidget {
  static const List<String> defaultSmeOptions = [
    'serverless-sme@google.com',
    'ai-agents-sme@google.com',
    'compliance-sme@google.com',
    'security-sme@google.com',
    'devops-sme@google.com',
    'ai-sme@google.com',
    'data-sme@google.com',
    'gke-sme@google.com',
    'analyst-sme@google.com',
    'davidjacobs@google.com',
    'nathenharvey@google.com',
    'sarahmiller@google.com',
    'enterprise-sales@google.com',
    'customer-eng@google.com',
  ];

  static const List<String> defaultOfferedOptions = [
    'Yes (Built-in)',
    'Yes (Preview)',
    'Partner / Add-on',
    'Roadmap',
  ];

  static const List<String> defaultStatusOptions = [
    'Draft',
    'In Review',
    'Approved',
    'Waiver Pending',
  ];

  static List<String> buildSmeOptions(List<RfiQuestionRow> questions) {
    final options = <String>[...defaultSmeOptions];
    for (final q in questions) {
      final sme = q.assignedSme.trim();
      if (sme.isNotEmpty && !options.contains(sme)) {
        options.add(sme);
      }
    }
    return List<String>.unmodifiable(options);
  }

  static List<String> _buildSelectUnion(
    List<String> defaults,
    Iterable<String> loadedValues,
  ) {
    final options = <String>[...defaults];
    for (final raw in loadedValues) {
      final trimmed = raw.trim();
      if (trimmed.isNotEmpty && !options.contains(trimmed)) {
        options.add(trimmed);
      }
    }
    return options;
  }

  final List<RfiQuestionRow> questions;
  final Function(RfiQuestionRow updatedRow)? onRowUpdated;
  final VoidCallback? onRunRagIngestion;
  final bool isReadOnly;
  final bool isLoading;
  final bool isIngesting;

  const PlutoSpreadsheetView({
    super.key,
    required this.questions,
    this.onRowUpdated,
    this.onRunRagIngestion,
    this.isReadOnly = false,
    this.isLoading = false,
    this.isIngesting = false,
  });

  @override
  State<PlutoSpreadsheetView> createState() => _PlutoSpreadsheetViewState();
}

class _PlutoSpreadsheetViewState extends State<PlutoSpreadsheetView> {
  late List<PlutoColumn> columns;
  late List<PlutoRow> rows;
  final Map<Key, RfiQuestionRow> _rowLookup = {};
  PlutoGridStateManager? _stateManager;
  String selectedTab = 'All Tabs';
  String _schemaKey = '';

  @override
  void initState() {
    super.initState();
    _rebuildColumns();
    _buildRows();
  }

  @override
  void dispose() {
    _stateManager = null;
    _rowLookup.clear();
    super.dispose();
  }

  @override
  void didUpdateWidget(covariant PlutoSpreadsheetView oldWidget) {
    super.didUpdateWidget(oldWidget);
    final questionsChanged = oldWidget.questions != widget.questions;
    final readOnlyChanged = oldWidget.isReadOnly != widget.isReadOnly;

    if (widget.isLoading || widget.questions.isEmpty) {
      _stateManager = null;
    }

    if (questionsChanged || readOnlyChanged) {
      final availableTabs = widget.questions.map((q) => q.worksheetTab).toSet();
      if (selectedTab != 'All Tabs' && !availableTabs.contains(selectedTab)) {
        selectedTab = 'All Tabs';
      }

      final previousSchemaKey = _schemaKey;
      _rebuildColumns();
      _buildRows();

      if (widget.isLoading || widget.questions.isEmpty || _schemaKey != previousSchemaKey) {
        _stateManager = null;
      } else if (_stateManager != null) {
        _stateManager!.removeAllRows();
        _stateManager!.appendRows(rows);
        _applyTabFilter();
      }
    }
  }

  void _rebuildColumns() {
    final smeOptions = PlutoSpreadsheetView.buildSmeOptions(widget.questions);
    final offeredOptions = PlutoSpreadsheetView._buildSelectUnion(
      PlutoSpreadsheetView.defaultOfferedOptions,
      widget.questions.map((q) => q.offeredNatively),
    );
    final statusOptions = PlutoSpreadsheetView._buildSelectUnion(
      PlutoSpreadsheetView.defaultStatusOptions,
      widget.questions.map((q) => q.status),
    );

    _schemaKey =
        '${widget.isReadOnly}|${smeOptions.join(',')}|${offeredOptions.join(',')}|${statusOptions.join(',')}';

    columns = [
      PlutoColumn(
        title: 'Section ID',
        field: 'section_id',
        type: PlutoColumnType.text(),
        width: 100,
        readOnly: true,
      ),
      PlutoColumn(
        title: 'Worksheet tab',
        field: 'worksheet_tab',
        type: PlutoColumnType.text(),
        width: 180,
        readOnly: true,
      ),
      PlutoColumn(
        title: 'RFI question text',
        field: 'question_text',
        type: PlutoColumnType.text(),
        width: 320,
        readOnly: true,
      ),
      PlutoColumn(
        title: 'Assigned SME',
        field: 'assigned_sme',
        type: PlutoColumnType.select(smeOptions),
        width: 210,
        readOnly: widget.isReadOnly,
      ),
      PlutoColumn(
        title: 'Confidence',
        field: 'grounding_confidence',
        type: PlutoColumnType.number(format: '#0.0'),
        width: 110,
        readOnly: true,
        renderer: (PlutoColumnRendererContext ctx) {
          return Align(
            alignment: Alignment.centerRight,
            child: Text(
              formatConfidencePercent(ctx.cell.value),
              style: const TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w600,
                color: Color(0xFF137333),
              ),
            ),
          );
        },
      ),
      PlutoColumn(
        title: 'Offered (built-in)',
        field: 'offered_natively',
        type: PlutoColumnType.select(offeredOptions),
        width: 150,
        readOnly: widget.isReadOnly,
      ),
      PlutoColumn(
        title: 'Grounded draft response',
        field: 'draft_response',
        type: PlutoColumnType.text(),
        width: 450,
        readOnly: widget.isReadOnly,
      ),
      PlutoColumn(
        title: 'Prior provenance source',
        field: 'source_rfi_title',
        type: PlutoColumnType.text(),
        width: 240,
        readOnly: true,
      ),
      PlutoColumn(
        title: 'Review status',
        field: 'status',
        type: PlutoColumnType.select(statusOptions),
        width: 130,
        readOnly: widget.isReadOnly,
      ),
    ];
  }

  void _buildRows() {
    _rowLookup.clear();
    rows = widget.questions.map((q) {
      final row = PlutoRow(cells: {
        'section_id': PlutoCell(value: q.sectionId),
        'worksheet_tab': PlutoCell(value: q.worksheetTab),
        'question_text': PlutoCell(value: q.questionText),
        'assigned_sme': PlutoCell(value: q.assignedSme),
        'grounding_confidence': PlutoCell(value: q.groundingConfidenceScore),
        'offered_natively': PlutoCell(value: q.offeredNatively),
        'draft_response': PlutoCell(value: q.draftResponse),
        'source_rfi_title': PlutoCell(value: q.sourceRfiTitle),
        'status': PlutoCell(value: q.status),
      });
      _rowLookup[row.key] = q;
      return row;
    }).toList();
  }

  void _applyTabFilter() {
    if (widget.isLoading || widget.questions.isEmpty) return;
    final manager = _stateManager;
    if (manager == null) return;
    if (selectedTab == 'All Tabs') {
      manager.setFilter(null);
    } else {
      final activeTab = selectedTab;
      manager.setFilter((PlutoRow row) {
        return row.cells['worksheet_tab']?.value?.toString() == activeTab;
      });
    }
  }

  Widget _buildEmptyState() {
    return Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 440),
        child: Card(
          elevation: 0,
          color: const Color(0xFFF8FAFC),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
            side: const BorderSide(color: Color(0xFFE2E8F0)),
          ),
          child: Padding(
            padding: const EdgeInsets.all(24.0),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: const Color(0xFF1A73E8).withValues(alpha: 0.1),
                    shape: BoxShape.circle,
                  ),
                  child: const Icon(
                    Icons.table_rows_outlined,
                    size: 28,
                    color: Color(0xFF1A73E8),
                  ),
                ),
                const SizedBox(height: 14),
                const Text(
                  'No RFI questions loaded for this workspace yet.',
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    fontWeight: FontWeight.w600,
                    fontSize: 15,
                    color: Color(0xFF0F172A),
                  ),
                ),
                const SizedBox(height: 8),
                Text(
                  widget.isReadOnly
                      ? 'This workspace is read-only. Ask a workspace owner to run RAG ingestion.'
                      : 'Run RAG ingestion to retrieve grounded answers and populate the questionnaire grid.',
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                    fontSize: 13,
                    color: Color(0xFF475569),
                    height: 1.4,
                  ),
                ),
                if (!widget.isReadOnly && widget.onRunRagIngestion != null) ...[
                  const SizedBox(height: 18),
                  ElevatedButton.icon(
                    style: ElevatedButton.styleFrom(
                      backgroundColor: const Color(0xFF1A73E8),
                      foregroundColor: Colors.white,
                      padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(8),
                      ),
                    ),
                    onPressed: widget.isIngesting ? null : widget.onRunRagIngestion,
                    icon: widget.isIngesting
                        ? const SizedBox(
                            width: 16,
                            height: 16,
                            child: CircularProgressIndicator(
                              strokeWidth: 2,
                              color: Colors.white,
                            ),
                          )
                        : const Icon(Icons.auto_awesome_outlined, size: 18),
                    label: Text(
                      widget.isIngesting ? 'Running RAG ingestion...' : 'Run RAG ingestion',
                      style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13),
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildLoadingState() {
    return const Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          SizedBox(
            width: 28,
            height: 28,
            child: CircularProgressIndicator(strokeWidth: 2.5),
          ),
          SizedBox(height: 12),
          Text(
            'Loading RFI questions...',
            style: TextStyle(fontSize: 13, color: Color(0xFF475569)),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    if (widget.isLoading || widget.questions.isEmpty) {
      _stateManager = null;
    }

    final tabs = ['All Tabs', ...widget.questions.map((q) => q.worksheetTab).toSet()];
    final visibleCount = selectedTab == 'All Tabs'
        ? widget.questions.length
        : widget.questions.where((q) => q.worksheetTab == selectedTab).length;
    final tabCount = tabs.length - 1;
    final String countLabel;
    if (widget.questions.isEmpty) {
      countLabel = '0 questions';
    } else if (selectedTab == 'All Tabs') {
      final qWord = widget.questions.length == 1 ? 'question' : 'questions';
      final tWord = tabCount == 1 ? 'tab' : 'tabs';
      countLabel = '${widget.questions.length} $qWord across $tabCount $tWord';
    } else {
      countLabel = '$visibleCount of ${widget.questions.length} questions ($selectedTab)';
    }

    return Container(
      decoration: BoxDecoration(
        color: Theme.of(context).cardColor,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: Colors.grey.withValues(alpha: 0.2)),
      ),
      padding: const EdgeInsets.all(16.0),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.table_chart_outlined, color: Color(0xFF1A73E8)),
              const SizedBox(width: 8),
              const Expanded(
                child: Text(
                  'Virtualized multi-tab questionnaire grid (PlutoGrid)',
                  style: TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
                  overflow: TextOverflow.ellipsis,
                ),
              ),
              const SizedBox(width: 8),
              Text(
                countLabel,
                style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
              ),
            ],
          ),
          const SizedBox(height: 12),
          if (widget.isLoading)
            Expanded(child: _buildLoadingState())
          else if (widget.questions.isEmpty)
            Expanded(child: _buildEmptyState())
          else ...[
            SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: Row(
                children: tabs.map((tab) {
                  final isSelected = tab == selectedTab;
                  return Padding(
                    padding: const EdgeInsets.only(right: 6.0),
                    child: ChoiceChip(
                      label: Text(
                        tab,
                        style: TextStyle(
                          fontSize: 12,
                          color: isSelected ? Colors.white : Colors.black87,
                        ),
                      ),
                      selected: isSelected,
                      selectedColor: const Color(0xFF1A73E8),
                      onSelected: (val) {
                        if (val) {
                          setState(() => selectedTab = tab);
                          _applyTabFilter();
                        }
                      },
                    ),
                  );
                }).toList(),
              ),
            ),
            const SizedBox(height: 12),
            Expanded(
              child: PlutoGrid(
                key: ValueKey(_schemaKey),
                columns: columns,
                rows: rows,
                configuration: const PlutoGridConfiguration(
                  style: PlutoGridStyleConfig(
                    gridBorderColor: Color(0xFFE2E8F0),
                    rowHeight: 44,
                    columnHeight: 38,
                    defaultCellPadding: EdgeInsets.symmetric(horizontal: 8),
                  ),
                ),
                onLoaded: (PlutoGridOnLoadedEvent event) {
                  _stateManager = event.stateManager;
                  _applyTabFilter();
                },
                onChanged: (PlutoGridOnChangedEvent event) {
                  if (widget.onRowUpdated == null) return;
                  final cells = event.row.cells;
                  final original = _rowLookup[event.row.key];
                  final updated = (original ??
                          RfiQuestionRow(
                            sectionId: cells['section_id']?.value?.toString() ?? '',
                            worksheetTab: cells['worksheet_tab']?.value?.toString() ?? '',
                            questionText: cells['question_text']?.value?.toString() ?? '',
                            assignedSme: cells['assigned_sme']?.value?.toString() ?? '',
                            sourceRfiTitle: cells['source_rfi_title']?.value?.toString() ?? '',
                            groundingConfidenceScore:
                                (cells['grounding_confidence']?.value as num?)?.toDouble() ?? 0.0,
                            draftResponse: cells['draft_response']?.value?.toString() ?? '',
                            offeredNatively: cells['offered_natively']?.value?.toString() ?? '',
                            status: cells['status']?.value?.toString() ?? 'Draft',
                          ))
                      .copyWith(
                    sectionId: cells['section_id']?.value?.toString() ?? '',
                    worksheetTab: cells['worksheet_tab']?.value?.toString() ?? '',
                    questionText: cells['question_text']?.value?.toString() ?? '',
                    assignedSme: cells['assigned_sme']?.value?.toString() ?? '',
                    sourceRfiTitle: cells['source_rfi_title']?.value?.toString() ?? '',
                    groundingConfidenceScore:
                        (cells['grounding_confidence']?.value as num?)?.toDouble() ?? 0.0,
                    draftResponse: cells['draft_response']?.value?.toString() ?? '',
                    offeredNatively: cells['offered_natively']?.value?.toString() ?? '',
                    status: cells['status']?.value?.toString() ?? 'Draft',
                  );
                  _rowLookup[event.row.key] = updated;
                  widget.onRowUpdated!(updated);
                },
              ),
            ),
          ],
        ],
      ),
    );
  }
}
