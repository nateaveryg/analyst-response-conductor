class RfiQuestionRow {
  final String? id;
  final String? workspaceId;
  final String sectionId;
  final String worksheetTab;
  final String questionText;
  final String assignedSme;
  final String sourceRfiTitle;
  final double groundingConfidenceScore;
  final String draftResponse;
  final String offeredNatively;
  final String status; // Draft, In Review, Approved, Waiver Pending

  const RfiQuestionRow({
    this.id,
    this.workspaceId,
    required this.sectionId,
    required this.worksheetTab,
    required this.questionText,
    required this.assignedSme,
    required this.sourceRfiTitle,
    required this.groundingConfidenceScore,
    required this.draftResponse,
    required this.offeredNatively,
    this.status = 'Draft',
  });

  static String? _nonEmptyString(dynamic value) {
    if (value == null) return null;
    final trimmed = value.toString().trim();
    return trimmed.isEmpty ? null : trimmed;
  }

  static String? _firstString(Map<String, dynamic> json, List<String> keys) {
    for (final key in keys) {
      final value = _nonEmptyString(json[key]);
      if (value != null) return value;
    }
    return null;
  }

  static double _parseScore(dynamic rawValue) {
    double? parsed;
    if (rawValue is num) {
      parsed = rawValue.toDouble();
    } else if (rawValue != null) {
      parsed = double.tryParse(rawValue.toString().replaceAll('%', '').trim());
    }
    if (parsed == null || parsed.isNaN || parsed.isInfinite) {
      return 0.0;
    }
    return parsed;
  }

  static String _normalizeOfferedValue(dynamic rawValue) {
    final value = _nonEmptyString(rawValue);
    if (value == null) return 'Yes (Built-in)';
    if (value.toLowerCase() == 'yes (native)') {
      return 'Yes (Built-in)';
    }
    return value;
  }

  factory RfiQuestionRow.fromJson(Map<String, dynamic> json) => RfiQuestionRow(
    id: _nonEmptyString(json['id']),
    workspaceId: _nonEmptyString(json['workspace_id']),
    sectionId: _firstString(json, const ['section_id', 'section_identifier']) ?? '',
    worksheetTab: _firstString(json, const ['worksheet_tab']) ?? 'General',
    questionText: _firstString(json, const ['question_text']) ?? '',
    assignedSme: _firstString(json, const ['assigned_sme', 'assigned_sme_id']) ?? 'analyst-sme@google.com',
    sourceRfiTitle: _firstString(json, const ['source_rfi_title']) ?? '',
    groundingConfidenceScore: _parseScore(json['grounding_confidence_score']),
    draftResponse: _firstString(json, const ['draft_response']) ?? '',
    offeredNatively: _normalizeOfferedValue(json['offered_natively']),
    status: _firstString(json, const ['status', 'response_status']) ?? 'Draft',
  );

  RfiQuestionRow copyWith({
    String? id,
    String? workspaceId,
    String? sectionId,
    String? worksheetTab,
    String? questionText,
    String? assignedSme,
    String? sourceRfiTitle,
    double? groundingConfidenceScore,
    String? draftResponse,
    String? offeredNatively,
    String? status,
  }) {
    return RfiQuestionRow(
      id: id ?? this.id,
      workspaceId: workspaceId ?? this.workspaceId,
      sectionId: sectionId ?? this.sectionId,
      worksheetTab: worksheetTab ?? this.worksheetTab,
      questionText: questionText ?? this.questionText,
      assignedSme: assignedSme ?? this.assignedSme,
      sourceRfiTitle: sourceRfiTitle ?? this.sourceRfiTitle,
      groundingConfidenceScore: groundingConfidenceScore ?? this.groundingConfidenceScore,
      draftResponse: draftResponse ?? this.draftResponse,
      offeredNatively: offeredNatively != null
          ? _normalizeOfferedValue(offeredNatively)
          : this.offeredNatively,
      status: status ?? this.status,
    );
  }

  Map<String, dynamic> toJson() => {
    if (id != null) 'id': id,
    if (workspaceId != null) 'workspace_id': workspaceId,
    'section_id': sectionId,
    'worksheet_tab': worksheetTab,
    'question_text': questionText,
    'assigned_sme': assignedSme,
    'source_rfi_title': sourceRfiTitle,
    'grounding_confidence_score': groundingConfidenceScore,
    'draft_response': draftResponse,
    'offered_natively': offeredNatively,
    'status': status,
  };

  Map<String, dynamic> toUpdateJson() => {
    'assigned_sme': assignedSme,
    'draft_response': draftResponse,
    'offered_natively': offeredNatively,
    'status': status,
  };
}
