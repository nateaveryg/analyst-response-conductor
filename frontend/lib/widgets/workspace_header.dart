import 'package:material_ui/material_ui.dart';
import '../models/workspace.dart';

class WorkspaceHeader extends StatelessWidget {
  final List<Workspace> workspaces;
  final Workspace? selectedWorkspace;
  final Function(Workspace) onWorkspaceSelected;
  final VoidCallback onNewWorkspace;
  final VoidCallback onOpenRadar;
  final VoidCallback onOpenArtifacts;

  const WorkspaceHeader({
    super.key,
    required this.workspaces,
    required this.selectedWorkspace,
    required this.onWorkspaceSelected,
    required this.onNewWorkspace,
    required this.onOpenRadar,
    required this.onOpenArtifacts,
  });

  @override
  Widget build(BuildContext context) {
    final bool isReadOnly = selectedWorkspace != null && !selectedWorkspace!.canEdit;

    return LayoutBuilder(
      builder: (BuildContext context, BoxConstraints constraints) {
        final bool isCompact = constraints.maxWidth < 1024;
        final bool isVeryCompact = constraints.maxWidth < 680;
        final double dropdownMaxWidth = isVeryCompact
            ? 170
            : (isCompact ? 220 : 300);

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
              // Platform Brand & Logo
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Container(
                    padding: const EdgeInsets.all(6),
                    decoration: BoxDecoration(
                      color: const Color(0xFF1A73E8).withValues(alpha: 0.2),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: const Icon(Icons.hub_outlined, color: Color(0xFF8AB4F8), size: 20),
                  ),
                  const SizedBox(width: 8),
                  Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'The Conductor v3',
                        style: TextStyle(
                          color: Colors.white,
                          fontSize: 14,
                          fontWeight: FontWeight.bold,
                          letterSpacing: 0.3,
                        ),
                      ),
                      if (!isCompact)
                        const Text(
                          'Analyst Response Agent • Go & Flutter Engine',
                          style: TextStyle(
                            color: Color(0xFF94A3B8),
                            fontSize: 10,
                          ),
                        ),
                    ],
                  ),
                ],
              ),
              SizedBox(width: isCompact ? 10 : 20),

              // Workspace Dropdown Switcher
              Flexible(
                child: ConstrainedBox(
                  constraints: BoxConstraints(maxWidth: dropdownMaxWidth, minWidth: 120),
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 2),
                    decoration: BoxDecoration(
                      color: const Color(0xFF0F172A),
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(color: const Color(0xFF334155)),
                    ),
                    child: DropdownButtonHideUnderline(
                      child: DropdownButton<String>(
                        isExpanded: true,
                        value: selectedWorkspace?.id,
                        dropdownColor: const Color(0xFF0F172A),
                        icon: const Icon(Icons.arrow_drop_down, color: Color(0xFF94A3B8)),
                        style: const TextStyle(color: Colors.white, fontSize: 13),
                        hint: const Text(
                          'Select Workspace',
                          style: TextStyle(color: Color(0xFF94A3B8)),
                          overflow: TextOverflow.ellipsis,
                        ),
                        items: workspaces.map((w) {
                          return DropdownMenuItem<String>(
                            value: w.id,
                            child: Row(
                              children: [
                                Icon(
                                  w.canEdit ? Icons.folder_open : Icons.lock_outline,
                                  size: 15,
                                  color: w.canEdit ? const Color(0xFF8AB4F8) : const Color(0xFFF2994A),
                                ),
                                const SizedBox(width: 6),
                                Expanded(
                                  child: Text(
                                    w.name,
                                    overflow: TextOverflow.ellipsis,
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
                                    child: const Text('Read-Only', style: TextStyle(color: Color(0xFFF2994A), fontSize: 9)),
                                  ),
                                ],
                              ],
                            ),
                          );
                        }).toList(),
                        onChanged: (id) {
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
              const SizedBox(width: 4),

              // New Workspace Button
              IconButton(
                tooltip: 'Create New Workspace',
                icon: const Icon(Icons.add_circle_outline, color: Color(0xFF8AB4F8), size: 20),
                onPressed: onNewWorkspace,
              ),

              if (isReadOnly && !isCompact) ...[
                const SizedBox(width: 8),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                  decoration: BoxDecoration(
                    color: const Color(0xFF7C2D12).withValues(alpha: 0.6),
                    borderRadius: BorderRadius.circular(6),
                    border: Border.all(color: const Color(0xFFF97316)),
                  ),
                  child: const Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(Icons.shield_outlined, color: Color(0xFFFB923C), size: 14),
                      SizedBox(width: 6),
                      Text(
                        'Enterprise Read-Only Mode (Owner: AR Leads)',
                        style: TextStyle(color: Color(0xFFFED7AA), fontSize: 11, fontWeight: FontWeight.w500),
                      ),
                    ],
                  ),
                ),
              ],

              const Spacer(),

              // Quick Action Header Buttons (responsive for desktop, tablet, and narrow screens)
              if (isVeryCompact)
                PopupMenuButton<String>(
                  tooltip: 'Workspace Actions',
                  icon: const Icon(Icons.more_vert, color: Color(0xFFCBD5E1)),
                  color: const Color(0xFF0F172A),
                  onSelected: (value) {
                    if (value == 'radar') {
                      onOpenRadar();
                    } else if (value == 'artifacts') {
                      onOpenArtifacts();
                    }
                  },
                  itemBuilder: (BuildContext context) => const [
                    PopupMenuItem<String>(
                      value: 'radar',
                      child: Row(
                        children: [
                          Icon(Icons.radar, size: 16, color: Color(0xFF8AB4F8)),
                          SizedBox(width: 8),
                          Text('Governance Radar', style: TextStyle(color: Colors.white, fontSize: 13)),
                        ],
                      ),
                    ),
                    PopupMenuItem<String>(
                      value: 'artifacts',
                      child: Row(
                        children: [
                          Icon(Icons.save_outlined, size: 16, color: Color(0xFFCBD5E1)),
                          SizedBox(width: 8),
                          Text('Saved Artifacts', style: TextStyle(color: Colors.white, fontSize: 13)),
                        ],
                      ),
                    ),
                  ],
                )
              else if (isCompact) ...[
                OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(
                    foregroundColor: const Color(0xFF8AB4F8),
                    side: const BorderSide(color: Color(0xFF334155)),
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                    minimumSize: const Size(0, 34),
                  ),
                  icon: const Icon(Icons.radar, size: 15),
                  label: const Text('Radar', style: TextStyle(fontSize: 12)),
                  onPressed: onOpenRadar,
                ),
                const SizedBox(width: 6),
                OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(
                    foregroundColor: const Color(0xFFCBD5E1),
                    side: const BorderSide(color: Color(0xFF334155)),
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                    minimumSize: const Size(0, 34),
                  ),
                  icon: const Icon(Icons.save_outlined, size: 15),
                  label: const Text('Artifacts', style: TextStyle(fontSize: 12)),
                  onPressed: onOpenArtifacts,
                ),
              ] else ...[
                OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(
                    foregroundColor: const Color(0xFF8AB4F8),
                    side: const BorderSide(color: Color(0xFF334155)),
                    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                  ),
                  icon: const Icon(Icons.radar, size: 16),
                  label: const Text('Governance Radar', style: TextStyle(fontSize: 12)),
                  onPressed: onOpenRadar,
                ),
                const SizedBox(width: 8),
                OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(
                    foregroundColor: const Color(0xFFCBD5E1),
                    side: const BorderSide(color: Color(0xFF334155)),
                    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                  ),
                  icon: const Icon(Icons.save_outlined, size: 16),
                  label: const Text('Saved Artifacts', style: TextStyle(fontSize: 12)),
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
