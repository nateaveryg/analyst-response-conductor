import 'dart:convert';

class A2UIButton {
  final String label;
  final String actionId;
  final String style; // primary, secondary, danger, success
  final Map<String, dynamic>? payload;

  A2UIButton({
    required this.label,
    required this.actionId,
    this.style = 'primary',
    this.payload,
  });

  factory A2UIButton.fromJson(Map<String, dynamic> json) {
    final actionObj = json['action'] is Map ? Map<String, dynamic>.from(json['action']) : null;
    final resolvedActionId = json['action_id'] ??
        actionObj?['name'] ??
        actionObj?['eventId'] ??
        json['id'] ??
        '';
    return A2UIButton(
      label: json['label']?.toString() ?? '',
      actionId: resolvedActionId.toString(),
      style: json['style']?.toString() ?? (json['primary'] == false ? 'secondary' : 'primary'),
      payload: json['payload'] is Map ? Map<String, dynamic>.from(json['payload']) : null,
    );
  }
}

class A2UIField {
  final String id;
  final String label;
  final String type; // text, textarea, select, file, number
  final dynamic defaultValue;
  final String? placeholder;
  final List<String>? options;
  final bool required;

  A2UIField({
    required this.id,
    required this.label,
    this.type = 'text',
    this.defaultValue,
    this.placeholder,
    this.options,
    this.required = false,
  });

  factory A2UIField.fromJson(Map<String, dynamic> json) {
    final binding = json['dataBinding']?.toString() ?? '';
    final normalizedId = binding.isNotEmpty
        ? binding.replaceFirst('/intake/', '').replaceAll('/', '')
        : (json['id'] ?? json['name'] ?? '').toString();
    final fieldType = json['type']?.toString() ?? (json['multiline'] == true ? 'textarea' : 'text');
    final rawPlaceholder = json['placeholder']?.toString().trim();
    return A2UIField(
      id: normalizedId,
      label: (json['label'] ?? json['name'] ?? '').toString(),
      type: fieldType,
      defaultValue: json['value'] ?? json['default_value'],
      placeholder: (rawPlaceholder != null && rawPlaceholder.isNotEmpty) ? rawPlaceholder : null,
      options: json['options'] != null ? List<String>.from(json['options']) : null,
      required: json['required'] == true,
    );
  }
}

class A2UITableData {
  final List<String> headers;
  final List<List<String>> rows;

  A2UITableData({
    required this.headers,
    required this.rows,
  });
}

class A2UISurfaceCard {
  final String cardId;
  final String title;
  final String? subtitle;
  final int phase;
  final double progressPercent;
  final String? markdownContent;
  final List<A2UIField> fields;
  final List<A2UIButton> actions;
  final List<A2UITableData> tables;
  final String protocolVersion;
  final String? activeModel;
  final Map<String, dynamic> metadata;

  A2UISurfaceCard({
    required this.cardId,
    required this.title,
    this.subtitle,
    required this.phase,
    this.progressPercent = 0.0,
    this.markdownContent,
    this.fields = const [],
    this.actions = const [],
    this.tables = const [],
    this.protocolVersion = '1.0',
    this.activeModel,
    this.metadata = const {},
  });

  /// Parses official A2UI 1.0 message streams (`createSurface`, `updateComponents`, `updateDataModel`).
  static A2UISurfaceCard? fromA2UIV1Messages(
    List<dynamic> messages, {
    Map<String, dynamic>? modelRouting,
  }) {
    if (messages.isEmpty) return null;

    String surfaceId = 'surface_card';
    int phase = 1;
    String? title;
    String? subtitle;
    final bodyParts = <String>[];
    final fields = <A2UIField>[];
    final actions = <A2UIButton>[];
    final tables = <A2UITableData>[];
    final dataModel = <String, dynamic>{};
    String? activeModel = modelRouting?['primary_model']?.toString();

    for (final rawMsg in messages) {
      if (rawMsg is! Map) continue;
      final msg = Map<String, dynamic>.from(rawMsg);
      if (msg['version']?.toString() != '1.0') continue;

      if (msg['createSurface'] is Map) {
        final cs = Map<String, dynamic>.from(msg['createSurface']);
        surfaceId = cs['surfaceId']?.toString() ?? surfaceId;
        if (cs['metadata'] is Map) {
          final meta = Map<String, dynamic>.from(cs['metadata']);
          if (meta['phase'] is int) phase = meta['phase'] as int;
          if (meta['modelRouting'] is Map) {
            final mr = Map<String, dynamic>.from(meta['modelRouting']);
            activeModel ??= mr['primary_model']?.toString();
          }
        }
      } else if (msg['updateDataModel'] is Map) {
        final udm = Map<String, dynamic>.from(msg['updateDataModel']);
        if (udm['value'] is Map) {
          final valMap = Map<String, dynamic>.from(udm['value']);
          valMap.forEach((k, v) {
            if (k != '__proto__' && k != 'constructor' && k != 'prototype') {
              dataModel[k] = v;
            }
          });
        }
      } else if (msg['updateComponents'] is Map) {
        final uc = Map<String, dynamic>.from(msg['updateComponents']);
        surfaceId = uc['surfaceId']?.toString() ?? surfaceId;
        final rawComps = uc['components'];
        if (rawComps is List) {
          for (final rawNode in rawComps) {
            if (rawNode is! Map) continue;
            final node = Map<String, dynamic>.from(rawNode);
            final ctype = node['component']?.toString() ?? '';
            if (ctype == 'Surface') continue; // Prohibited by A2UI 1.0 spec

            switch (ctype) {
              case 'Text':
                final text = node['text']?.toString() ?? '';
                final hint = node['usageHint']?.toString() ?? 'body';
                if (hint == 'h2' && (title == null || title.isEmpty)) {
                  title = text;
                } else if (hint == 'caption' && subtitle == null) {
                  subtitle = text;
                } else if (text.isNotEmpty) {
                  bodyParts.add(text);
                }
                break;
              case 'SectionBox':
                final header = node['header']?.toString() ?? '';
                final items = node['items'] is List
                    ? (node['items'] as List).map((e) => '- ${e.toString()}').join('\n')
                    : '';
                if (header.isNotEmpty || items.isNotEmpty) {
                  bodyParts.add('### $header\n$items');
                }
                break;
              case 'Table':
                final headers = node['headers'] is List
                    ? (node['headers'] as List).map((e) => e.toString()).toList()
                    : <String>[];
                final rows = <List<String>>[];
                if (node['rows'] is List) {
                  for (final r in node['rows'] as List) {
                    if (r is List) {
                      rows.add(r.map((c) => c.toString()).toList());
                    }
                  }
                }
                if (headers.isNotEmpty || rows.isNotEmpty) {
                  tables.add(A2UITableData(headers: headers, rows: rows));
                }
                break;
              case 'TextField':
                fields.add(A2UIField.fromJson(node));
                break;
              case 'Button':
                actions.add(A2UIButton.fromJson(node));
                break;
            }
          }
        }
      }
    }

    return A2UISurfaceCard(
      cardId: surfaceId,
      title: title ?? 'A2UI 1.0 Surface ($surfaceId)',
      subtitle: subtitle,
      phase: phase,
      progressPercent: (phase / 7.0) * 100.0,
      markdownContent: bodyParts.isNotEmpty ? bodyParts.join('\n\n') : null,
      fields: fields,
      actions: actions,
      tables: tables,
      protocolVersion: '1.0',
      activeModel: activeModel,
      metadata: dataModel,
    );
  }

  factory A2UISurfaceCard.fromJson(Map<String, dynamic> json) {
    var rawFields = List<dynamic>.from(json['fields'] as List? ?? []);
    var rawActions = List<dynamic>.from(json['actions'] as List? ?? []);
    String cardId = json['card_id'] ?? json['id'] ?? 'card-unknown';
    String title = json['title'] ?? '';
    String? subtitle = json['subtitle'];
    int phase = json['phase'] ?? 1;
    double progressPercent = (json['progress_percent'] as num?)?.toDouble() ?? 0.0;
    String? markdownContent = json['markdown_content'] ?? json['content'];
    Map<String, dynamic> metadata = Map<String, dynamic>.from(json['metadata'] as Map? ?? {});

    if (json['components'] is List) {
      final components = json['components'] as List;
      for (final comp in components) {
        if (comp is Map) {
          final compMap = Map<String, dynamic>.from(comp);
          final props = compMap['properties'];
          if (props is Map) {
            final propsMap = Map<String, dynamic>.from(props);
            if (propsMap['card_id'] != null && cardId == 'card-unknown') {
              cardId = propsMap['card_id'].toString();
            }
            if (propsMap['title'] != null && title.isEmpty) {
              title = propsMap['title'].toString();
            }
            if (propsMap['subtitle'] != null && (subtitle == null || subtitle.isEmpty)) {
              subtitle = propsMap['subtitle'].toString();
            }
            if (markdownContent == null || markdownContent.isEmpty) {
              if (propsMap['markdown_content'] != null) {
                markdownContent = propsMap['markdown_content'].toString();
              } else if (propsMap['content'] != null) {
                markdownContent = propsMap['content'].toString();
              } else if (propsMap['description'] != null) {
                markdownContent = propsMap['description'].toString();
              }
            }
            if (propsMap['fields'] is List) {
              rawFields.addAll(propsMap['fields'] as List);
            }
            if (propsMap['actions'] is List) {
              rawActions.addAll(propsMap['actions'] as List);
            }
            propsMap.forEach((key, val) {
              if (!const {'fields', 'actions', 'title', 'subtitle', 'description', 'markdown_content', 'content', 'children'}.contains(key)) {
                metadata[key] = val;
              }
            });
          }
        }
      }
    }

    return A2UISurfaceCard(
      cardId: cardId,
      title: title,
      subtitle: subtitle,
      phase: phase,
      progressPercent: progressPercent,
      markdownContent: markdownContent,
      fields: rawFields.map((f) {
        if (f is Map) {
          return A2UIField.fromJson(Map<String, dynamic>.from(f));
        }
        return null;
      }).whereType<A2UIField>().toList(),
      actions: rawActions.map((a) {
        if (a is Map) {
          return A2UIButton.fromJson(Map<String, dynamic>.from(a));
        }
        return null;
      }).whereType<A2UIButton>().toList(),
      metadata: metadata,
    );
  }

  static A2UISurfaceCard? tryParseA2UIBlock(String rawContent) {
    final regex = RegExp(r'<a2ui-json>([\s\S]*?)<\/a2ui-json>');
    final match = regex.firstMatch(rawContent);
    if (match != null && match.group(1) != null) {
      try {
        final decoded = jsonDecode(match.group(1)!.trim());
        if (decoded is List) {
          return fromA2UIV1Messages(decoded);
        }
        if (decoded is Map<String, dynamic>) {
          if (decoded['version'] == '1.0') {
            return fromA2UIV1Messages([decoded]);
          }
          return A2UISurfaceCard.fromJson(decoded);
        }
      } catch (_) {}
    }
    return null;
  }
}
