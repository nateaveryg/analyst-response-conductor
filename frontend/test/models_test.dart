import 'dart:async';
import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:rficonductorv3_client/main.dart';
import 'package:rficonductorv3_client/models/workspace.dart';
import 'package:rficonductorv3_client/models/a2ui_surface.dart';
import 'package:rficonductorv3_client/models/governance.dart';
import 'package:rficonductorv3_client/models/rfi_questionnaire.dart';
import 'package:rficonductorv3_client/services/api_service.dart';
import 'package:rficonductorv3_client/widgets/journey_stepper.dart';
import 'package:rficonductorv3_client/widgets/pluto_spreadsheet_view.dart';

void main() {
  group('Workspace Model Tests', () {
    test('Deserializes workspace with co_editors_json', () {
      final json = {
        'id': 'ws-123',
        'name': 'Gartner MQ 2026',
        'report_type': 'CNAP',
        'description': 'Test workspace',
        'owner_email': 'owner@google.com',
        'co_editors_json': jsonEncode(['editor1@google.com', 'editor2@google.com']),
        'is_default': true,
        'can_edit': true,
        'current_phase': 2,
        'last_completed_step': 'narrative_strategy',
      };

      final ws = Workspace.fromJson(json);
      expect(ws.id, 'ws-123');
      expect(ws.name, 'Gartner MQ 2026');
      expect(ws.coEditors.length, 2);
      expect(ws.currentPhase, 2);
      expect(ws.canEdit, true);
    });
  });

  group('A2UI Surface Model Tests', () {
    test('Parses <a2ui-json> tag block successfully', () {
      final raw = '''
Here is the briefing:
<a2ui-json>
{
  "card_id": "card-intake",
  "title": "Phase 1: Criteria Document Intake",
  "phase": 1,
  "progress_percent": 14.0,
  "markdown_content": "### Upload Criteria Document",
  "fields": [
    {
      "id": "report_name",
      "label": "Analyst Report Name",
      "type": "text",
      "default_value": "DevSecOps Platforms, 2026",
      "required": true
    }
  ],
  "actions": [
    {
      "label": "Run Evaluation",
      "action_id": "submit_criteria_analysis",
      "style": "primary"
    }
  ]
}
</a2ui-json>
''';

      final surface = A2UISurfaceCard.tryParseA2UIBlock(raw);
      expect(surface, isNotNull);
      expect(surface!.cardId, 'card-intake');
      expect(surface.phase, 1);
      expect(surface.fields.length, 1);
      expect(surface.actions.length, 1);
      expect(surface.actions.first.actionId, 'submit_criteria_analysis');
    });

    test('Parses nested components[].properties from Go backend', () {
      final nestedJson = {
        'surface_id': 'phase1_intake',
        'card_id': 'card-intake',
        'phase': 1,
        'progress_percent': 14.0,
        'title': 'Phase 1: Universal Analyst Document Intake & Evaluation Scope',
        'components': [
          {
            'type': 'Container',
            'properties': {
              'style': {'padding': '12px'},
            }
          },
          {
            'type': 'Card',
            'properties': {
              'title': 'Phase 1: Universal Analyst Document Intake & Evaluation Scope',
              'subtitle': 'Step 1A: Document Link Intake & Context Ingestion',
              'description': 'Active Evaluation Scope: DevSecOps. 1A: Document Link Intake confirmed.',
              'fields': [
                {
                  'name': 'welcome_packet_url',
                  'label': 'Welcome Packet URL',
                  'type': 'text',
                  'placeholder': 'https://docs.google.com/...'
                }
              ],
              'actions': [
                {
                  'action_id': 'submit_criteria_analysis',
                  'label': 'Run Portfolio Eligibility Evaluation',
                  'primary': true
                }
              ]
            }
          }
        ]
      };

      final card = A2UISurfaceCard.fromJson(nestedJson);
      expect(card.cardId, 'card-intake');
      expect(card.phase, 1);
      expect(card.subtitle, 'Step 1A: Document Link Intake & Context Ingestion');
      expect(card.markdownContent, contains('Active Evaluation Scope'));
      expect(card.fields.length, 1);
      expect(card.fields.first.id, 'welcome_packet_url');
      expect(card.fields.first.label, 'Welcome Packet URL');
      expect(card.fields.first.defaultValue, isNull);
      expect(card.fields.first.placeholder, 'https://docs.google.com/...');
      expect(card.actions.length, 1);
      expect(card.actions.first.actionId, 'submit_criteria_analysis');
      expect(card.actions.first.style, 'primary');
    });

    test('Parses official A2UI 1.0 message envelopes', () {
      final messages = [
        {
          'version': '1.0',
          'createSurface': {
            'surfaceId': 'phase1_intake',
            'catalogId': 'https://a2ui.org/specification/v1_0/standard_catalog.json',
            'metadata': {
              'phase': 1,
              'modelRouting': {'primary_model': 'gemini-4-neon'},
            },
          },
        },
        {
          'version': '1.0',
          'updateComponents': {
            'surfaceId': 'phase1_intake',
            'components': [
              {'id': 'title_1', 'component': 'Text', 'text': 'Phase 1 Intake', 'usageHint': 'h2'},
              {'id': 'btn_1', 'component': 'Button', 'label': 'Continue', 'action': {'name': 'submit_criteria_analysis'}},
            ],
          },
        },
      ];

      final surface = A2UISurfaceCard.fromA2UIV1Messages(messages);
      expect(surface, isNotNull);
      expect(surface!.protocolVersion, '1.0');
      expect(surface.activeModel, 'gemini-4-neon');
      expect(surface.title, 'Phase 1 Intake');
      expect(surface.actions.length, 1);
      expect(surface.actions.first.actionId, 'submit_criteria_analysis');
    });
  });

  group('Governance Model Tests', () {
    test('Deserializes GovernanceRadarReport and DeficitAttestationWaiver', () {
      final json = {
        'workspace_id': 'ws-456',
        'overall_compliance_score': 0.98,
        'rag_grounding_fidelity': 0.99,
        'active_waivers_count': 1,
        'waivers_approved': true,
        'sovereign_residency_compliant': true,
        'sovereign_region': 'europe-west3',
        'oss_licenses_cleared': true,
        'commercial_rates_verified': true,
        'waivers': [
          {
            'waiver_id': 'w-1',
            'workspace_id': 'ws-456',
            'feature_name': 'Agent Mode',
            'current_status': 'PUBLIC_PREVIEW',
            'target_ga_date': '2026-10-01',
            'fallback_mitigation': 'Isolate to Module 5',
            'product_gm_approver': 'gm@google.com',
            'legal_counsel_approver': 'legal@google.com',
            'is_approved': true,
            'manifest_sha256': 'abc123sha'
          }
        ]
      };

      final report = GovernanceRadarReport.fromJson(json);
      expect(report.workspaceId, 'ws-456');
      expect(report.overallComplianceScore, 0.98);
      expect(report.waivers.length, 1);
      expect(report.waivers.first.isApproved, true);
      expect(report.waivers.first.productGmApprover, 'gm@google.com');
    });
  });

  group('RFI Questionnaire Model Tests', () {
    test('Deserializes RfiQuestionRow', () {
      final json = {
        'section_id': '1.1.1',
        'worksheet_tab': 'Tab 1: Architecture',
        'question_text': 'Describe serverless cold start latency.',
        'assigned_sme': 'serverless-sme@google.com',
        'source_rfi_title': 'Google Cloud Run Architecture 2026',
        'grounding_confidence_score': 98.8,
        'draft_response': 'Cloud Run delivers sub-50ms cold starts.',
        'offered_natively': 'Yes (Built-in)',
        'status': 'Approved'
      };

      final q = RfiQuestionRow.fromJson(json);
      expect(q.sectionId, '1.1.1');
      expect(q.groundingConfidenceScore, 98.8);
      expect(q.status, 'Approved');
    });

    test('Formats PlutoGrid confidence percentages without double-multiplication', () {
      expect(formatConfidencePercent(98.4), '98.4%');
      expect(formatConfidencePercent(0.984), '98.4%');
      expect(formatConfidencePercent(99.1), '99.1%');
      expect(formatConfidencePercent(100.0), '100.0%');
      expect(formatConfidencePercent(null), '0.0%');
    });

    test('JourneyStepper Phase 7 uses inclusive Primary Publication wording', () {
      expect(JourneyStepper.phases.length, 7);
      expect(JourneyStepper.phases.last['title'], 'Phase 7: Primary Publication');
      for (final p in JourneyStepper.phases) {
        expect(p['title']!.toLowerCase(), isNot(contains('master')));
      }
    });

    test('RfiQuestionRow normalizes dual backend keys, Yes (Native), and preserves id/workspaceId', () {
      final dbShaped = RfiQuestionRow.fromJson({
        'id': 'q-uuid-101',
        'workspace_id': 'ws-uuid-999',
        'section_identifier': '2.4.1',
        'worksheet_tab': 'Tab 2: Security',
        'question_text': 'Describe Workload Identity Federation.',
        'assigned_sme_id': 'compliance-sme@google.com',
        'source_rfi_title': '2025 Gartner CNAP',
        'grounding_confidence_score': '97.5%',
        'draft_response': 'Workload Identity Federation avoids static keys.',
        'offered_natively': 'Yes (Native)',
        'response_status': 'In Review',
      });

      expect(dbShaped.id, 'q-uuid-101');
      expect(dbShaped.workspaceId, 'ws-uuid-999');
      expect(dbShaped.sectionId, '2.4.1');
      expect(dbShaped.assignedSme, 'compliance-sme@google.com');
      expect(dbShaped.groundingConfidenceScore, 97.5);
      expect(dbShaped.offeredNatively, 'Yes (Built-in)');
      expect(dbShaped.status, 'In Review');

      final updated = dbShaped.copyWith(
        draftResponse: 'Updated grounded answer.',
        offeredNatively: 'Yes (Native)',
        status: 'Approved',
      );
      expect(updated.id, 'q-uuid-101');
      expect(updated.workspaceId, 'ws-uuid-999');
      expect(updated.offeredNatively, 'Yes (Built-in)');
      expect(updated.status, 'Approved');

      final invalidScore = RfiQuestionRow.fromJson({
        'section_id': '2.4.2',
        'question_text': 'Score guard check',
        'grounding_confidence_score': double.nan,
      });
      expect(invalidScore.groundingConfidenceScore, 0.0);
    });

    test('PlutoSpreadsheetView.buildSmeOptions includes backend defaults and dynamic SMEs', () {
      final options = PlutoSpreadsheetView.buildSmeOptions(const [
        RfiQuestionRow(
          id: 'q-1',
          sectionId: '1.1',
          worksheetTab: 'Tab 1',
          questionText: 'Q1',
          assignedSme: 'custom-networking-sme@google.com',
          sourceRfiTitle: 'Doc',
          groundingConfidenceScore: 95.0,
          draftResponse: 'Draft',
          offeredNatively: 'Yes (Built-in)',
        ),
        RfiQuestionRow(
          id: 'q-2',
          sectionId: '1.2',
          worksheetTab: 'Tab 1',
          questionText: 'Q2',
          assignedSme: 'serverless-sme@google.com',
          sourceRfiTitle: 'Doc',
          groundingConfidenceScore: 96.0,
          draftResponse: 'Draft',
          offeredNatively: 'Yes (Built-in)',
        ),
      ]);

      expect(options, contains('serverless-sme@google.com'));
      expect(options, contains('ai-agents-sme@google.com'));
      expect(options, contains('compliance-sme@google.com'));
      expect(options, contains('custom-networking-sme@google.com'));
      expect(options.where((s) => s == 'serverless-sme@google.com').length, 1);
    });
  });

  group('ApiService Live Contract Tests (MockClient)', () {
    void assertNoSpoofedIdentityHeaders(Map<String, String> headers) {
      final lowerKeys = headers.keys.map((k) => k.toLowerCase()).toSet();
      expect(lowerKeys, isNot(contains('x-goog-authenticated-user-email')));
      expect(lowerKeys, isNot(contains('x-user-email')));
    }

    test('getAuthenticatedUser parses IAP user and never sends spoofed identity headers', () async {
      final capturedRequests = <http.Request>[];
      final mockClient = MockClient((request) async {
        capturedRequests.add(request);
        assertNoSpoofedIdentityHeaders(request.headers);
        if (request.url.path == '/api/v1/auth/me') {
          return http.Response(
            jsonEncode({
              'email': 'verified-analyst@google.com',
              'authenticated': true,
              'provider': 'cloud_iap',
            }),
            200,
          );
        }
        return http.Response('not found', 404);
      });

      final api = ApiService(baseUrl: 'https://conductor.test', client: mockClient);
      final user = await api.getAuthenticatedUser();
      expect(user.email, 'verified-analyst@google.com');
      expect(user.authenticated, true);
      expect(user.provider, 'cloud_iap');
      expect(capturedRequests.length, 1);

      final unauthApi = ApiService(
        baseUrl: 'https://conductor.test',
        client: MockClient((_) async => http.Response('{"error":"unauthorized"}', 401)),
      );
      await expectLater(unauthApi.getAuthenticatedUser(), throwsException);
    });

    test('listRfiQuestions, ingestRfiQuestions, and updateRfiQuestion use canonical endpoints', () async {
      final requests = <http.Request>[];
      final mockClient = MockClient((request) async {
        requests.add(request);
        assertNoSpoofedIdentityHeaders(request.headers);

        if (request.method == 'GET' && request.url.path == '/api/v1/rfi/questions') {
          expect(request.url.queryParameters['workspace_id'], 'ws-123');
          return http.Response(
            jsonEncode([
              {
                'id': 'q-001',
                'workspace_id': 'ws-123',
                'section_id': '1.1.1',
                'worksheet_tab': 'Tab 1: Architecture',
                'question_text': 'Describe Cloud Run autoscaling.',
                'assigned_sme': 'serverless-sme@google.com',
                'source_rfi_title': 'Cloud Run Specs 2026',
                'grounding_confidence_score': 98.4,
                'draft_response': 'Cloud Run scales to zero automatically.',
                'offered_natively': 'Yes (Built-in)',
                'status': 'Draft',
              },
            ]),
            200,
          );
        }

        if (request.method == 'POST' && request.url.path == '/api/v1/rfi/ingest') {
          final body = jsonDecode(request.body) as Map<String, dynamic>;
          expect(body['workspace_id'], 'ws-123');
          expect(body['report_name'], 'DevSecOps 2026');
          expect(body['sheet_content'], 'Q1: Describe SLSA');
          return http.Response(
            jsonEncode({
              'progress': {'total_questions': 1, 'average_grounding': 97.2},
              'questions': [
                {
                  'id': 'q-002',
                  'workspace_id': 'ws-123',
                  'section_id': '3.1.1',
                  'worksheet_tab': 'Tab 3: Supply Chain',
                  'question_text': 'Describe SLSA provenance.',
                  'assigned_sme': 'devops-sme@google.com',
                  'source_rfi_title': 'SLSA Level 3 Specs',
                  'grounding_confidence_score': 97.2,
                  'draft_response': 'Cloud Build produces SLSA Level 3 provenance.',
                  'offered_natively': 'Yes (Built-in)',
                  'status': 'Draft',
                },
              ],
            }),
            200,
          );
        }

        if (request.method == 'PUT' && request.url.path == '/api/v1/rfi/questions/q-001') {
          final body = jsonDecode(request.body) as Map<String, dynamic>;
          expect(body['assigned_sme'], 'ai-agents-sme@google.com');
          expect(body['status'], 'Approved');
          return http.Response(
            jsonEncode({
              'id': 'q-001',
              'workspace_id': 'ws-123',
              'section_id': '1.1.1',
              'worksheet_tab': 'Tab 1: Architecture',
              'question_text': 'Describe Cloud Run autoscaling.',
              'assigned_sme': 'ai-agents-sme@google.com',
              'source_rfi_title': 'Cloud Run Specs 2026',
              'grounding_confidence_score': 98.4,
              'draft_response': 'Approved response.',
              'offered_natively': 'Yes (Built-in)',
              'status': 'Approved',
            }),
            200,
          );
        }

        return http.Response('unexpected request', 404);
      });

      final api = ApiService(baseUrl: 'https://conductor.test', client: mockClient);
      final listed = await api.listRfiQuestions(workspaceId: 'ws-123');
      expect(listed.length, 1);
      expect(listed.first.id, 'q-001');
      expect(() => listed.add(listed.first), throwsUnsupportedError);

      final ingested = await api.ingestRfiQuestions(
        workspaceId: 'ws-123',
        sheetContent: 'Q1: Describe SLSA',
        reportName: 'DevSecOps 2026',
      );
      expect(ingested.progress['total_questions'], 1);
      expect(ingested.questions.length, 1);
      expect(ingested.questions.first.id, 'q-002');

      final updated = await api.updateRfiQuestion(
        questionId: 'q-001',
        assignedSme: 'ai-agents-sme@google.com',
        draftResponse: 'Approved response.',
        offeredNatively: 'Yes (Built-in)',
        status: 'Approved',
      );
      expect(updated.status, 'Approved');
      expect(updated.assignedSme, 'ai-agents-sme@google.com');
      expect(requests.length, 3);
    });

    test('signWaiver sends ONLY role payload and never emits approver_email or spoofed headers', () async {
      Map<String, dynamic>? sentBody;
      final mockClient = MockClient((request) async {
        assertNoSpoofedIdentityHeaders(request.headers);
        expect(request.method, 'POST');
        expect(request.url.path, '/api/v1/governance/waivers/waiver-42/sign');
        sentBody = jsonDecode(request.body) as Map<String, dynamic>;
        return http.Response(
          jsonEncode({
            'waiver_id': 'waiver-42',
            'workspace_id': 'ws-123',
            'feature_name': 'Agent Mode',
            'current_status': 'PUBLIC_PREVIEW',
            'target_ga_date': '2026-10-01',
            'fallback_mitigation': 'Roadmap module',
            'product_gm_approver': 'verified-analyst@google.com',
            'legal_counsel_approver': '',
            'is_approved': false,
            'manifest_sha256': 'hash123',
          }),
          200,
        );
      });

      final api = ApiService(baseUrl: 'https://conductor.test', client: mockClient);
      final signed = await api.signWaiver(waiverId: 'waiver-42', role: 'PRODUCT_GM');
      expect(sentBody, equals({'role': 'PRODUCT_GM'}));
      expect(sentBody!.containsKey('approver_email'), isFalse);
      expect(signed.productGmApprover, 'verified-analyst@google.com');
    });
  });

  group('ConductorMainScreen Widget State Tests', () {
    setUpAll(() {
      GoogleFonts.config.allowRuntimeFetching = false;
    });

    Future<void> configureDesktopViewport(WidgetTester tester) async {
      tester.view.physicalSize = const Size(1440, 900);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.reset);
    }

    Map<String, dynamic> workspaceJson({int phase = 1, bool canEdit = true}) => {
      'id': '11111111-1111-1111-1111-111111111111',
      'name': 'Live Enterprise Workspace',
      'report_type': 'DevSecOps Platforms, 2026',
      'description': 'Live backend workspace',
      'owner_email': 'verified-analyst@google.com',
      'co_editors_json': '["*@google.com"]',
      'is_default': true,
      'can_edit': canEdit,
      'current_phase': phase,
      'last_completed_step': 'Phase $phase',
    };

    testWidgets('shows loading banner while startup requests are in flight, then settles', (tester) async {
      await configureDesktopViewport(tester);
      final authGate = Completer<http.Response>();
      final wsGate = Completer<http.Response>();

      final mockClient = MockClient((request) async {
        if (request.url.path == '/api/v1/auth/me') {
          return authGate.future;
        }
        if (request.url.path == '/api/v1/workspaces') {
          return wsGate.future;
        }
        if (request.url.path == '/api/v1/rfi/questions') {
          return http.Response('[]', 200);
        }
        if (request.url.path == '/api/v1/a2ui/chat') {
          return http.Response(jsonEncode({'response': 'Welcome to live Conductor.'}), 200);
        }
        return http.Response('{}', 200);
      });

      final api = ApiService(baseUrl: 'https://conductor.test', client: mockClient);
      await tester.pumpWidget(ConductorApp(apiService: api));
      await tester.pump();

      expect(find.text('Loading workspaces...'), findsWidgets);

      authGate.complete(http.Response(
        jsonEncode({'email': 'verified-analyst@google.com', 'authenticated': true, 'provider': 'cloud_iap'}),
        200,
      ));
      wsGate.complete(http.Response(jsonEncode([workspaceJson(phase: 1)]), 200));

      await tester.pumpAndSettle();
      expect(find.text('Loading workspaces...'), findsNothing);
      expect(find.text('verified-analyst@google.com'), findsOneWidget);
      expect(find.text('averyn@google.com'), findsNothing);
    });

    testWidgets('shows empty state with Run RAG ingestion CTA in Phase 4 when backend returns []', (tester) async {
      await configureDesktopViewport(tester);
      final mockClient = MockClient((request) async {
        if (request.url.path == '/api/v1/auth/me') {
          return http.Response(
            jsonEncode({'email': 'verified-analyst@google.com', 'authenticated': true, 'provider': 'cloud_iap'}),
            200,
          );
        }
        if (request.url.path == '/api/v1/workspaces') {
          return http.Response(jsonEncode([workspaceJson(phase: 4)]), 200);
        }
        if (request.url.path == '/api/v1/rfi/questions') {
          return http.Response('[]', 200);
        }
        if (request.url.path == '/api/v1/a2ui/chat') {
          return http.Response(jsonEncode({'response': 'Resumed Phase 4.'}), 200);
        }
        return http.Response('{}', 200);
      });

      final api = ApiService(baseUrl: 'https://conductor.test', client: mockClient);
      await tester.pumpWidget(ConductorApp(apiService: api));
      await tester.pumpAndSettle();

      expect(find.text('No RFI questions loaded for this workspace yet.'), findsOneWidget);
      expect(find.text('Run RAG ingestion'), findsOneWidget);
      expect(find.text('SEC-01'), findsNothing);
      expect(find.text('averyn@google.com'), findsNothing);
    });

    testWidgets('shows error banner on API failure and recovers when Retry is tapped', (tester) async {
      await configureDesktopViewport(tester);
      var wsAttempts = 0;

      final mockClient = MockClient((request) async {
        if (request.url.path == '/api/v1/auth/me') {
          return http.Response(
            jsonEncode({'email': 'retry-user@google.com', 'authenticated': true, 'provider': 'cloud_iap'}),
            200,
          );
        }
        if (request.url.path == '/api/v1/workspaces') {
          wsAttempts++;
          if (wsAttempts == 1) {
            return http.Response('{"error":"db down"}', 500);
          }
          return http.Response(jsonEncode([workspaceJson(phase: 1)]), 200);
        }
        if (request.url.path == '/api/v1/rfi/questions') {
          return http.Response('[]', 200);
        }
        if (request.url.path == '/api/v1/a2ui/chat') {
          return http.Response(jsonEncode({'response': 'Recovered workspace chat.'}), 200);
        }
        return http.Response('{}', 200);
      });

      final api = ApiService(baseUrl: 'https://conductor.test', client: mockClient);
      await tester.pumpWidget(ConductorApp(apiService: api));
      await tester.pumpAndSettle();

      expect(find.text('Could not load workspaces. Check your connection and try again.'), findsOneWidget);
      expect(find.text('Retry'), findsOneWidget);

      await tester.tap(find.text('Retry'));
      await tester.pumpAndSettle();

      expect(wsAttempts, 2);
      expect(find.text('Could not load workspaces. Check your connection and try again.'), findsNothing);
      expect(find.text('Live Enterprise Workspace'), findsOneWidget);
      expect(find.text('retry-user@google.com'), findsOneWidget);
    });

    testWidgets('renders live API RFI rows in Phase 4 without hardcoded sample rows', (tester) async {
      await configureDesktopViewport(tester);
      final mockClient = MockClient((request) async {
        if (request.url.path == '/api/v1/auth/me') {
          return http.Response(
            jsonEncode({'email': 'live-reviewer@google.com', 'authenticated': true, 'provider': 'cloud_iap'}),
            200,
          );
        }
        if (request.url.path == '/api/v1/workspaces') {
          return http.Response(jsonEncode([workspaceJson(phase: 4)]), 200);
        }
        if (request.url.path == '/api/v1/rfi/questions') {
          return http.Response(
            jsonEncode([
              {
                'id': 'live-row-1',
                'workspace_id': '11111111-1111-1111-1111-111111111111',
                'section_id': 'LIVE-9.1',
                'worksheet_tab': 'Tab 1: Live API',
                'question_text': 'Live API question from Cloud SQL.',
                'assigned_sme': 'serverless-sme@google.com',
                'source_rfi_title': 'Cloud Run Production Specs',
                'grounding_confidence_score': 98.4,
                'draft_response': 'Cloud Run serves live verified responses.',
                'offered_natively': 'Yes (Built-in)',
                'status': 'Approved',
              },
            ]),
            200,
          );
        }
        if (request.url.path == '/api/v1/a2ui/chat') {
          return http.Response(jsonEncode({'response': 'Live Phase 4 loaded.'}), 200);
        }
        return http.Response('{}', 200);
      });

      final api = ApiService(baseUrl: 'https://conductor.test', client: mockClient);
      await tester.pumpWidget(ConductorApp(apiService: api));
      await tester.pumpAndSettle();

      expect(find.text('live-reviewer@google.com'), findsOneWidget);
      expect(find.text('1 question across 1 tab'), findsOneWidget);
      expect(find.text('LIVE-9.1'), findsOneWidget);
      expect(find.text('Live API question from Cloud SQL.'), findsOneWidget);
      expect(find.text('SEC-01'), findsNothing);
      expect(find.text('averyn@google.com'), findsNothing);
    });

    testWidgets('PlutoSpreadsheetView resets missing tab to All Tabs and handles isLoading toggle safely', (tester) async {
      await configureDesktopViewport(tester);

      final ws1Rows = List<RfiQuestionRow>.unmodifiable(const [
        RfiQuestionRow(
          id: 'r-1',
          workspaceId: 'ws-1',
          sectionId: '1.1',
          worksheetTab: 'Tab Alpha',
          questionText: 'Alpha question',
          assignedSme: 'serverless-sme@google.com',
          sourceRfiTitle: 'Doc Alpha',
          groundingConfidenceScore: 95.0,
          draftResponse: 'Alpha draft',
          offeredNatively: 'Yes (Built-in)',
          status: 'Draft',
        ),
        RfiQuestionRow(
          id: 'r-2',
          workspaceId: 'ws-1',
          sectionId: '1.2',
          worksheetTab: 'Tab Beta',
          questionText: 'Beta question',
          assignedSme: 'ai-agents-sme@google.com',
          sourceRfiTitle: 'Doc Beta',
          groundingConfidenceScore: 96.0,
          draftResponse: 'Beta draft',
          offeredNatively: 'Yes (Built-in)',
          status: 'Draft',
        ),
      ]);

      final ws2Rows = List<RfiQuestionRow>.unmodifiable(const [
        RfiQuestionRow(
          id: 'r-3',
          workspaceId: 'ws-2',
          sectionId: '2.1',
          worksheetTab: 'Tab Gamma',
          questionText: 'Gamma question',
          assignedSme: 'compliance-sme@google.com',
          sourceRfiTitle: 'Doc Gamma',
          groundingConfidenceScore: 97.0,
          draftResponse: 'Gamma draft',
          offeredNatively: 'Yes (Built-in)',
          status: 'Approved',
        ),
      ]);

      Widget buildHost({required List<RfiQuestionRow> questions, required bool isLoading}) {
        return MaterialApp(
          builder: (context, child) {
            // ignore: deprecated_member_use
            return MaterialUiCompatibilityBridge(child: child ?? const SizedBox.shrink());
          },
          home: Scaffold(
            body: SizedBox(
              width: 1200,
              height: 600,
              child: PlutoSpreadsheetView(
                questions: questions,
                isLoading: isLoading,
              ),
            ),
          ),
        );
      }

      // 1. Mount workspace 1 rows and select 'Tab Beta'
      await tester.pumpWidget(buildHost(questions: ws1Rows, isLoading: false));
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(ChoiceChip, 'Tab Beta'));
      await tester.pumpAndSettle();
      expect(find.text('1 of 2 questions (Tab Beta)'), findsOneWidget);

      // 2. Toggle isLoading: true (unmounts PlutoGrid and clears _stateManager)
      await tester.pumpWidget(buildHost(questions: ws1Rows, isLoading: true));
      await tester.pump();
      expect(find.text('Loading RFI questions...'), findsOneWidget);

      // 3. Toggle isLoading: false with workspace 2 rows lacking 'Tab Beta' -> resets to 'All Tabs' with no disposed-manager crash
      await tester.pumpWidget(buildHost(questions: ws2Rows, isLoading: false));
      await tester.pumpAndSettle();
      expect(find.text('1 question across 1 tab'), findsOneWidget);
      expect(find.text('Gamma question'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('RFI Retry clears RFI error banner without wiping unrelated Cloud IAP auth error banner', (tester) async {
      await configureDesktopViewport(tester);

      // Scenario A: RFI fails on first load, Retry recovers and clears RFI banner cleanly.
      var rfiAttempts = 0;
      final retryClient = MockClient((request) async {
        if (request.url.path == '/api/v1/auth/me') {
          return http.Response(
            jsonEncode({'email': 'rfi-retry@google.com', 'authenticated': true, 'provider': 'cloud_iap'}),
            200,
          );
        }
        if (request.url.path == '/api/v1/workspaces') {
          return http.Response(jsonEncode([workspaceJson(phase: 4)]), 200);
        }
        if (request.url.path == '/api/v1/rfi/questions') {
          rfiAttempts++;
          if (rfiAttempts == 1) {
            return http.Response('{"detail":"temporary db error"}', 500);
          }
          return http.Response(
            jsonEncode([
              {
                'id': 'q-recovered',
                'workspace_id': '11111111-1111-1111-1111-111111111111',
                'section_id': 'REC-1',
                'worksheet_tab': 'Tab 1',
                'question_text': 'Recovered live question.',
                'assigned_sme': 'serverless-sme@google.com',
                'source_rfi_title': 'Specs',
                'grounding_confidence_score': 98.0,
                'draft_response': 'Recovered response.',
                'offered_natively': 'Yes (Built-in)',
                'status': 'Draft',
              },
            ]),
            200,
          );
        }
        if (request.url.path == '/api/v1/a2ui/chat') {
          return http.Response(jsonEncode({'response': 'Phase 4 ready.'}), 200);
        }
        return http.Response('{}', 200);
      });

      await tester.pumpWidget(ConductorApp(apiService: ApiService(baseUrl: 'https://conductor.test', client: retryClient)));
      await tester.pumpAndSettle();

      expect(find.text('Could not load RFI questions. Check your connection and try again.'), findsOneWidget);
      await tester.tap(find.text('Retry'));
      await tester.pumpAndSettle();

      expect(rfiAttempts, 2);
      expect(find.text('Could not load RFI questions. Check your connection and try again.'), findsNothing);
      expect(find.text('Recovered live question.'), findsOneWidget);

      // Scenario B: Unrelated Cloud IAP auth error banner stays visible even after RFI load succeeds.
      final authFailClient = MockClient((request) async {
        if (request.url.path == '/api/v1/auth/me') {
          return http.Response('{"detail":"unauthorized"}', 401);
        }
        if (request.url.path == '/api/v1/workspaces') {
          return http.Response(jsonEncode([workspaceJson(phase: 4)]), 200);
        }
        if (request.url.path == '/api/v1/rfi/questions') {
          return http.Response('[]', 200);
        }
        if (request.url.path == '/api/v1/a2ui/chat') {
          return http.Response(jsonEncode({'response': 'Loaded.'}), 200);
        }
        return http.Response('{}', 200);
      });

      await tester.pumpWidget(ConductorApp(
        key: const ValueKey('auth-fail-host'),
        apiService: ApiService(baseUrl: 'https://conductor.test', client: authFailClient),
      ));
      await tester.pumpAndSettle();

      expect(
        find.text('Could not verify Cloud IAP identity. Sign in again and try again.'),
        findsOneWidget,
      );
    });

    testWidgets('openRadarModal clears top activity bar before presenting GovernanceRadarModal', (tester) async {
      await configureDesktopViewport(tester);
      final radarGate = Completer<http.Response>();

      final mockClient = MockClient((request) async {
        if (request.url.path == '/api/v1/auth/me') {
          return http.Response(
            jsonEncode({'email': 'radar-user@google.com', 'authenticated': true, 'provider': 'cloud_iap'}),
            200,
          );
        }
        if (request.url.path == '/api/v1/workspaces') {
          return http.Response(jsonEncode([workspaceJson(phase: 1)]), 200);
        }
        if (request.url.path == '/api/v1/rfi/questions') {
          return http.Response('[]', 200);
        }
        if (request.url.path == '/api/v1/a2ui/chat') {
          return http.Response(jsonEncode({'response': 'Welcome.'}), 200);
        }
        if (request.url.path == '/api/v1/governance/scorecard') {
          return radarGate.future;
        }
        return http.Response('{}', 200);
      });

      await tester.pumpWidget(ConductorApp(apiService: ApiService(baseUrl: 'https://conductor.test', client: mockClient)));
      await tester.pumpAndSettle();

      final indeterminateActivityBar = find.byWidgetPredicate(
        (w) => w is LinearProgressIndicator && w.value == null,
      );

      await tester.tap(find.text('Governance radar'));
      await tester.pump();
      expect(indeterminateActivityBar, findsOneWidget);

      radarGate.complete(http.Response(
        jsonEncode({
          'workspace_id': '11111111-1111-1111-1111-111111111111',
          'overall_compliance_score': 0.97,
          'rag_grounding_fidelity': 0.98,
          'active_waivers_count': 0,
          'waivers_approved': true,
          'sovereign_residency_compliant': true,
          'sovereign_region': 'EU-West4',
          'oss_licenses_cleared': true,
          'commercial_rates_verified': true,
          'waivers': [],
        }),
        200,
      ));
      await tester.pumpAndSettle();

      // Activity bar must be cleared while modal is still open (not stuck until modal closes).
      expect(indeterminateActivityBar, findsNothing);
      expect(find.byType(Dialog), findsOneWidget);
    });
  });
}
