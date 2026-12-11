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
  final List<RfiQuestionRow> questions;
  final Function(RfiQuestionRow updatedRow)? onRowUpdated;
  final bool isReadOnly;

  const PlutoSpreadsheetView({
    super.key,
    required this.questions,
    this.onRowUpdated,
    this.isReadOnly = false,
  });

  @override
  State<PlutoSpreadsheetView> createState() => _PlutoSpreadsheetViewState();
}

class _PlutoSpreadsheetViewState extends State<PlutoSpreadsheetView> {
  late final List<PlutoColumn> columns;
  late List<PlutoRow> rows;
  PlutoGridStateManager? _stateManager;
  String selectedTab = 'All Tabs';

  @override
  void initState() {
    super.initState();
    _buildColumns();
    _buildRows();
  }

  @override
  void didUpdateWidget(covariant PlutoSpreadsheetView oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.questions != widget.questions) {
      _buildRows();
      if (_stateManager != null) {
        _stateManager!.removeAllRows();
        _stateManager!.appendRows(rows);
        _applyTabFilter();
      }
    }
  }

  void _buildColumns() {
    columns = [
      PlutoColumn(
        title: 'Section ID',
        field: 'section_id',
        type: PlutoColumnType.text(),
        width: 100,
        readOnly: true,
      ),
      PlutoColumn(
        title: 'Worksheet Tab',
        field: 'worksheet_tab',
        type: PlutoColumnType.text(),
        width: 180,
        readOnly: true,
      ),
      PlutoColumn(
        title: 'RFI Question Text',
        field: 'question_text',
        type: PlutoColumnType.text(),
        width: 320,
        readOnly: true,
      ),
      PlutoColumn(
        title: 'Assigned SME',
        field: 'assigned_sme',
        type: PlutoColumnType.select([
          'security-sme@google.com',
          'devops-sme@google.com',
          'ai-sme@google.com',
          'data-sme@google.com',
          'gke-sme@google.com',
          'davidjacobs@google.com',
          'nathenharvey@google.com',
          'sarahmiller@google.com',
          'enterprise-sales@google.com',
          'customer-eng@google.com',
        ]),
        width: 200,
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
        title: 'Offered (Built-in)',
        field: 'offered_natively',
        type: PlutoColumnType.select(['Yes (Built-in)', 'Yes (Preview)', 'Partner / Add-on', 'Roadmap']),
        width: 150,
        readOnly: widget.isReadOnly,
      ),
      PlutoColumn(
        title: 'Grounded Draft Response',
        field: 'draft_response',
        type: PlutoColumnType.text(),
        width: 450,
        readOnly: widget.isReadOnly,
      ),
      PlutoColumn(
        title: 'Prior Provenance Source',
        field: 'source_rfi_title',
        type: PlutoColumnType.text(),
        width: 240,
        readOnly: true,
      ),
      PlutoColumn(
        title: 'Review Status',
        field: 'status',
        type: PlutoColumnType.select(['Draft', 'In Review', 'Approved', 'Waiver Pending']),
        width: 130,
        readOnly: widget.isReadOnly,
      ),
    ];
  }

  void _buildRows() {
    rows = widget.questions.map((q) {
      return PlutoRow(cells: {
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
    }).toList();
  }

  void _applyTabFilter() {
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

  @override
  Widget build(BuildContext context) {
    final tabs = ['All Tabs', ...widget.questions.map((q) => q.worksheetTab).toSet()];
    final visibleCount = selectedTab == 'All Tabs'
        ? widget.questions.length
        : widget.questions.where((q) => q.worksheetTab == selectedTab).length;
    final countLabel = selectedTab == 'All Tabs'
        ? '${widget.questions.length} Questions across ${tabs.length - 1} Tabs'
        : '$visibleCount of ${widget.questions.length} Questions ($selectedTab)';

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
                  'Virtualized Multi-Tab Questionnaire Grid (PlutoGrid)',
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
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: Row(
              children: tabs.map((tab) {
                final isSelected = tab == selectedTab;
                return Padding(
                  padding: const EdgeInsets.only(right: 6.0),
                  child: ChoiceChip(
                    label: Text(tab, style: TextStyle(fontSize: 12, color: isSelected ? Colors.white : Colors.black87)),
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
                final updated = RfiQuestionRow(
                  sectionId: cells['section_id']?.value?.toString() ?? '',
                  worksheetTab: cells['worksheet_tab']?.value?.toString() ?? '',
                  questionText: cells['question_text']?.value?.toString() ?? '',
                  assignedSme: cells['assigned_sme']?.value?.toString() ?? '',
                  sourceRfiTitle: cells['source_rfi_title']?.value?.toString() ?? '',
                  groundingConfidenceScore: (cells['grounding_confidence']?.value as num?)?.toDouble() ?? 0.0,
                  draftResponse: cells['draft_response']?.value?.toString() ?? '',
                  offeredNatively: cells['offered_natively']?.value?.toString() ?? '',
                  status: cells['status']?.value?.toString() ?? 'Draft',
                );
                widget.onRowUpdated!(updated);
              },
            ),
          ),
        ],
      ),
    );
  }
}
