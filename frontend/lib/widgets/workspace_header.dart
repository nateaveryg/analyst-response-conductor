import 'package:material_ui/material_ui.dart';
import '../models/workspace.dart';

class WorkspaceHeader extends StatelessWidget {
  final List<Workspace> workspaces;
  final Workspace? selectedWorkspace;
  final String? authenticatedUserEmail;
  final bool isLoadingWorkspaces;
  final Function(Workspace) onWorkspaceSelected;
  final VoidCallback onNewWorkspace;
  final VoidCallback onOpenRadar;
  final VoidCallback onOpenArtifacts;

  const WorkspaceHeader({
    super.key,
    required this.workspaces,
    required this.selectedWorkspace,
    this.authenticatedUserEmail,
    this.isLoadingWorkspaces = false,
    required this.onWorkspaceSelected,
    required this.onNewWorkspace,
    required this.onOpenRadar,
    required this.onOpenArtifacts,
  });

  Widget _buildIdentityBadge({required bool isCompact}) {
    final email = authenticatedUserEmail?.trim() ?? '';
    if (email.isEmpty) {
      return const SizedBox.shrink();
    }

    return Flexible(
      child: Tooltip(
        message: 'Verified Cloud IAP identity: $email',
        child: Container(
          constraints: BoxConstraints(maxWidth: isCompact ? 160 : 200),
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 5),
          decoration: BoxDecoration(
            color: const Color(0xFF0F172A),
            borderRadius: BorderRadius.circular(16),
            border: Border.all(color: const Color(0xFF334155)),
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(
                Icons.verified_user_outlined,
                size: 14,
                color: Color(0xFF8AB4F8),
              ),
              const SizedBox(width: 5),
              Flexible(
                child: Text(
                  email,
                  overflow: TextOverflow.ellipsis,
                  maxLines: 1,
                  style: const TextStyle(
                    color: Color(0xFFE2E8F0),
                    fontSize: 11,
                    fontWeight: FontWeight.w500,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final bool isReadOnly = selectedWorkspace != null && !selectedWorkspace!.canEdit;
    final String? selectedId = selectedWorkspace != null &&
            workspaces.any((w) => w.id == selectedWorkspace!.id)
        ? selectedWorkspace!.id
        : null;
    final String userEmail = authenticatedUserEmail?.trim() ?? '';

    return LayoutBuilder(
      builder: (BuildContext context, BoxConstraints constraints) {
        final bool isCompact = constraints.maxWidth < 1180;
        final bool isVeryCompact = constraints.maxWidth < 760;
        final double dropdownMaxWidth = isVeryCompact
            ? 170
            : (isCompact ? 180 : 240);

        return Container(
          height: 60,
          padding: EdgeInsets.symmetric(horizontal: isCompact ? 10.0 : 16.0),
          decoration: const BoxDecoration(
            color: Color(0xFF1E293B),
            border: Border(
              bottom: BorderSide(color: Color(0xFF334155)),
            ),
          ),
          child: Row(
            children: [
              // Platform brand and logo
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Container(
                    padding: const EdgeInsets.all(6),
                    decoration: BoxDecoration(
                      color: const Color(0xFF1A73E8).withValues(alpha: 0.2),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: const Icon(Icons.hub_outlined, color: Color(0xFF8AB4F8), size: 18),
                  ),
                  const SizedBox(width: 8),
                  Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'The Conductor v3',
                        style: TextStyle(
                          color: Colors.white,
                          fontSize: isCompact ? 13 : 14,
                          fontWeight: FontWeight.bold,
                          letterSpacing: 0.2,
                        ),
                      ),
                      if (!isCompact)
                        const Text(
                          'Analyst Response Agent',
                          style: TextStyle(
                            color: Color(0xFF94A3B8),
                            fontSize: 10,
                          ),
                        ),
                    ],
                  ),
                ],
              ),
              SizedBox(width: isCompact ? 8 : 14),

              // Workspace dropdown switcher
              Flexible(
                flex: isVeryCompact ? 4 : 2,
                child: ConstrainedBox(
                  constraints: BoxConstraints(maxWidth: dropdownMaxWidth),
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                    decoration: BoxDecoration(
                      color: const Color(0xFF0F172A),
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(color: const Color(0xFF334155)),
                    ),
                    child: DropdownButtonHideUnderline(
                      child: DropdownButton<String>(
                        isExpanded: true,
                        value: selectedId,
                        dropdownColor: const Color(0xFF0F172A),
                        icon: const Icon(Icons.arrow_drop_down, color: Color(0xFF94A3B8)),
                        style: const TextStyle(color: Colors.white, fontSize: 12),
                        hint: Text(
                          isLoadingWorkspaces ? 'Loading workspaces...' : 'Select workspace',
                          style: const TextStyle(color: Color(0xFF94A3B8), fontSize: 12),
                          overflow: TextOverflow.ellipsis,
                        ),
                        selectedItemBuilder: (BuildContext context) {
                          return workspaces.map((w) {
                            return Row(
                              children: [
                                Icon(
                                  w.canEdit ? Icons.folder_open : Icons.lock_outline,
                                  size: 14,
                                  color: w.canEdit ? const Color(0xFF8AB4F8) : const Color(0xFFF2994A),
                                ),
                                const SizedBox(width: 6),
                                Expanded(
                                  child: Text(
                                    w.name,
                                    overflow: TextOverflow.ellipsis,
                                    maxLines: 1,
                                  ),
                                ),
                              ],
                            );
                          }).toList();
                        },
                        items: workspaces.map((w) {
                          return DropdownMenuItem<String>(
                            value: w.id,
                            child: Row(
                              children: [
                                Icon(
                                  w.canEdit ? Icons.folder_open : Icons.lock_outline,
                                  size: 14,
                                  color: w.canEdit ? const Color(0xFF8AB4F8) : const Color(0xFFF2994A),
                                ),
                                const SizedBox(width: 6),
                                Expanded(
                                  child: Text(
                                    w.name,
                                    overflow: TextOverflow.ellipsis,
                                    maxLines: 1,
                                  ),
                                ),
                                if (!w.canEdit) ...[
                                  const SizedBox(width: 4),
                                  Container(
                                    padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 2),
                                    decoration: BoxDecoration(
                                      color: const Color(0xFFF2994A).withValues(alpha: 0.2),
                                      borderRadius: BorderRadius.circular(4),
                                    ),
                                    child: const Text(
                                      'Read-only',
                                      style: TextStyle(color: Color(0xFFF2994A), fontSize: 9),
                                    ),
                                  ),
                                ],
                              ],
                            ),
                          );
                        }).toList(),
                        onChanged: workspaces.isEmpty
                            ? null
                            : (id) {
                                if (id != null) {
                                  final ws = workspaces.firstWhere((w) => w.id == id);
                                  onWorkspaceSelected(ws);
                                }
                              },
                      ),
                    ),
                  ),
                ),
              ),
              const SizedBox(width: 2),

              // New workspace button
              IconButton(
                tooltip: 'Create new workspace',
                constraints: const BoxConstraints(minWidth: 34, minHeight: 34),
                padding: const EdgeInsets.all(6),
                icon: const Icon(Icons.add_circle_outline, color: Color(0xFF8AB4F8), size: 20),
                onPressed: onNewWorkspace,
              ),

              if (isReadOnly && !isCompact) ...[
                const SizedBox(width: 6),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                  decoration: BoxDecoration(
                    color: const Color(0xFF7C2D12).withValues(alpha: 0.6),
                    borderRadius: BorderRadius.circular(6),
                    border: Border.all(color: const Color(0xFFF97316)),
                  ),
                  child: const Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(Icons.shield_outlined, color: Color(0xFFFB923C), size: 13),
                      SizedBox(width: 4),
                      Text(
                        'Read-only',
                        style: TextStyle(color: Color(0xFFFED7AA), fontSize: 11, fontWeight: FontWeight.w500),
                      ),
                    ],
                  ),
                ),
              ],

              const Spacer(),

              // Authenticated Cloud IAP user badge and quick action buttons
              if (isVeryCompact) ...[
                if (userEmail.isNotEmpty)
                  Tooltip(
                    message: 'Verified Cloud IAP identity: $userEmail',
                    child: const Padding(
                      padding: EdgeInsets.only(right: 2),
                      child: Icon(
                        Icons.verified_user_outlined,
                        size: 18,
                        color: Color(0xFF8AB4F8),
                      ),
                    ),
                  ),
                PopupMenuButton<String>(
                  tooltip: 'Workspace actions',
                  icon: const Icon(Icons.more_vert, color: Color(0xFFCBD5E1)),
                  color: const Color(0xFF0F172A),
                  onSelected: (value) {
                    if (value == 'radar') {
                      onOpenRadar();
                    } else if (value == 'artifacts') {
                      onOpenArtifacts();
                    }
                  },
                  itemBuilder: (BuildContext context) => [
                    if (userEmail.isNotEmpty)
                      PopupMenuItem<String>(
                        enabled: false,
                        value: 'identity',
                        child: Row(
                          children: [
                            const Icon(Icons.verified_user_outlined, size: 15, color: Color(0xFF8AB4F8)),
                            const SizedBox(width: 8),
                            Expanded(
                              child: Text(
                                userEmail,
                                overflow: TextOverflow.ellipsis,
                                style: const TextStyle(color: Color(0xFF94A3B8), fontSize: 12),
                              ),
                            ),
                          ],
                        ),
                      ),
                    const PopupMenuItem<String>(
                      value: 'radar',
                      child: Row(
                        children: [
                          Icon(Icons.radar, size: 16, color: Color(0xFF8AB4F8)),
                          SizedBox(width: 8),
                          Text('Governance radar', style: TextStyle(color: Colors.white, fontSize: 13)),
                        ],
                      ),
                    ),
                    const PopupMenuItem<String>(
                      value: 'artifacts',
                      child: Row(
                        children: [
                          Icon(Icons.save_outlined, size: 16, color: Color(0xFFCBD5E1)),
                          SizedBox(width: 8),
                          Text('Saved artifacts', style: TextStyle(color: Colors.white, fontSize: 13)),
                        ],
                      ),
                    ),
                  ],
                ),
              ] else if (isCompact) ...[
                if (userEmail.isNotEmpty) ...[
                  _buildIdentityBadge(isCompact: true),
                  const SizedBox(width: 6),
                ],
                OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(
                    foregroundColor: const Color(0xFF8AB4F8),
                    side: const BorderSide(color: Color(0xFF334155)),
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
                    minimumSize: const Size(0, 32),
                  ),
                  icon: const Icon(Icons.radar, size: 14),
                  label: const Text('Radar', style: TextStyle(fontSize: 11)),
                  onPressed: onOpenRadar,
                ),
                const SizedBox(width: 6),
                OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(
                    foregroundColor: const Color(0xFFCBD5E1),
                    side: const BorderSide(color: Color(0xFF334155)),
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
                    minimumSize: const Size(0, 32),
                  ),
                  icon: const Icon(Icons.save_outlined, size: 14),
                  label: const Text('Artifacts', style: TextStyle(fontSize: 11)),
                  onPressed: onOpenArtifacts,
                ),
              ] else ...[
                if (userEmail.isNotEmpty) ...[
                  _buildIdentityBadge(isCompact: false),
                  const SizedBox(width: 8),
                ],
                OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(
                    foregroundColor: const Color(0xFF8AB4F8),
                    side: const BorderSide(color: Color(0xFF334155)),
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                    minimumSize: const Size(0, 34),
                  ),
                  icon: const Icon(Icons.radar, size: 15),
                  label: const Text('Governance radar', style: TextStyle(fontSize: 11)),
                  onPressed: onOpenRadar,
                ),
                const SizedBox(width: 6),
                OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(
                    foregroundColor: const Color(0xFFCBD5E1),
                    side: const BorderSide(color: Color(0xFF334155)),
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                    minimumSize: const Size(0, 34),
                  ),
                  icon: const Icon(Icons.save_outlined, size: 15),
                  label: const Text('Saved artifacts', style: TextStyle(fontSize: 11)),
                  onPressed: onOpenArtifacts,
                ),
              ],
            ],
          ),
        );
      },
    );
  }
}
