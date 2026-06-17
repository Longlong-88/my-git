import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { orgApi } from "@/services/api";
import { PageHeader } from "@/components/page-header";
import { PageMeta } from "@/components/page-meta";
import { GlassCard } from "@/components/ui/glass-card";
import { GlassButton } from "@/components/ui/glass-button";
import { GlassInput } from "@/components/ui/glass-input";
import { GlassBadge } from "@/components/ui/glass-badge";
import { GlassModal } from "@/components/ui/glass-modal";
import { GlassSkeleton } from "@/components/ui/glass-skeleton";
import { StatusDisplay } from "@/components/status-display";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { cn } from "@/lib/utils";
import { notify } from "@/lib/toast";
import { Plus, Trash2, UserPlus, LogOut, Loader2, Building2, Copy } from "lucide-react";
import type { OrganizationResponse, OrganizationMemberResponse } from "@/types/api";

const ROLE_VARIANTS: Record<string, "success" | "warning" | "info" | "neutral"> = {
  admin: "warning",
  manager: "info",
  viewer: "neutral",
};

export default function OrganizationsPage() {
  const { t } = useTranslation();

  const ROLE_LABELS: Record<string, string> = {
    admin: t("organizations.roles.admin"),
    manager: t("organizations.roles.manager"),
    viewer: t("organizations.roles.viewer"),
  };
  const queryClient = useQueryClient();

  const [selectedOrgId, setSelectedOrgId] = useState<number | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [inviteOpen, setInviteOpen] = useState(false);
  const [addMemberOpen, setAddMemberOpen] = useState(false);

  // Form states
  const [orgName, setOrgName] = useState("");
  const [orgDesc, setOrgDesc] = useState("");
  const [orgSlug, setOrgSlug] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("viewer");
  const [addMemberEmail, setAddMemberEmail] = useState("");
  const [addMemberRole, setAddMemberRole] = useState("viewer");
  const [formError, setFormError] = useState("");
  const [editOpen, setEditOpen] = useState(false);
  const [editName, setEditName] = useState("");
  const [editDesc, setEditDesc] = useState("");

  const orgs = useQuery({
    queryKey: ["organizations"],
    queryFn: () => orgApi.list(),
  });

  const members = useQuery({
    queryKey: ["orgMembers", selectedOrgId],
    queryFn: () => orgApi.members(selectedOrgId!),
    enabled: !!selectedOrgId,
  });

  const invitations = useQuery({
    queryKey: ["orgInvitations", selectedOrgId],
    queryFn: () => orgApi.invitations(selectedOrgId!),
    enabled: !!selectedOrgId,
  });

  const selectedOrg = orgs.data?.find((o) => o.id === selectedOrgId);

  const createMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => orgApi.create(body as unknown as import("@/types/api").OrgCreateRequest),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["organizations"] });
      notify.success("组织已创建");
      setCreateOpen(false);
      setOrgName(""); setOrgDesc(""); setOrgSlug("");
      setFormError("");
    },
    onError: (err) => {
      const msg = err instanceof Error ? err.message : "创建组织失败";
      setFormError(msg);
      notify.error(msg);
    },
  });

  const inviteMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => orgApi.createInvitation(selectedOrgId!, body as unknown as import("@/types/api").InvitationCreateRequest),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["orgInvitations", selectedOrgId] });
      notify.success("邀请已发送");
      setInviteOpen(false);
      setInviteEmail(""); setInviteRole("viewer");
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "发送邀请失败"),
  });

  const addMemberMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => orgApi.addMember(selectedOrgId!, body as unknown as import("@/types/api").OrgAddMemberRequest),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["orgMembers", selectedOrgId] });
      notify.success("成员已添加");
      setAddMemberOpen(false);
      setAddMemberEmail(""); setAddMemberRole("viewer");
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "添加成员失败"),
  });

  const removeMutation = useMutation({
    mutationFn: (memberId: number) => orgApi.removeMember(selectedOrgId!, memberId),
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ["orgMembers", selectedOrgId] }); notify.success("成员已移除"); },
    onError: (err) => notify.error(err instanceof Error ? err.message : "移除成员失败"),
  });

  const leaveMutation = useMutation({
    mutationFn: (orgId: number) => orgApi.leave(orgId),
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ["organizations"] }); notify.success("已离开组织"); },
    onError: (err) => notify.error(err instanceof Error ? err.message : "离开组织失败"),
  });

  const deleteMutation = useMutation({
    mutationFn: (orgId: number) => orgApi.delete(orgId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["organizations"] });
      notify.success("组织已删除");
      setSelectedOrgId(null);
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "删除组织失败"),
  });

  const updateMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => orgApi.update(selectedOrgId!, body as unknown as import("@/types/api").OrgUpdateRequest),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["organizations"] });
      notify.success("组织已更新");
      setEditOpen(false);
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "更新组织失败"),
  });

  const deleteInviteMutation = useMutation({
    mutationFn: (invitationId: number) => orgApi.deleteInvitation(selectedOrgId!, invitationId),
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ["orgInvitations", selectedOrgId] }); notify.success("邀请已撤销"); },
    onError: (err) => notify.error(err instanceof Error ? err.message : "撤销邀请失败"),
  });

  return (
    <div className="space-y-6">
      <PageMeta titleKey="pageTitle.organizations" />
      <PageHeader
        title={t("nav.organizations")}
        actions={
          <GlassButton glassVariant="filled" size="sm" onClick={() => setCreateOpen(true)}>
            <Plus className="size-4 mr-1" />{t("organizations.createOrg")}
          </GlassButton>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left: Org list */}
        <GlassCard className="p-4 lg:col-span-1">
          <h4 className="text-sm font-medium text-muted-foreground mb-3">{t("organizations.orgList")}</h4>
          {orgs.isLoading ? (
            <GlassSkeleton variant="text" lines={5} />
          ) : orgs.error ? (
            <StatusDisplay variant="error" description={orgs.error.message} onAction={() => orgs.refetch()} />
          ) : !orgs.data?.length ? (
            <StatusDisplay variant="empty" title={t("organizations.noOrgs")} description="" />
          ) : (
            <div className="space-y-1">
              {orgs.data.map((org: OrganizationResponse) => (
                <button
                  key={org.id}
                  onClick={() => setSelectedOrgId(org.id)}
                  className={cn(
                    "w-full text-left p-3 rounded-lg transition-colors",
                    selectedOrgId === org.id
                      ? "bg-[var(--brand-accent)]/10 border border-[var(--brand-accent)]/20"
                      : "hover:bg-white/10 border border-transparent",
                  )}
                >
                  <div className="flex items-center gap-2">
                    <Building2 className="size-4 shrink-0" />
                    <span className="text-sm font-medium truncate">{org.name}</span>
                    <GlassBadge variant={ROLE_VARIANTS[org.role] ?? "neutral"} className="ml-auto shrink-0">
                      {ROLE_LABELS[org.role] ?? org.role}
                    </GlassBadge>
                  </div>
                  <div className="flex gap-3 mt-1.5 text-xs text-muted-foreground">
                    <span>{t("organizations.memberCount", { count: org.member_count })}</span>
                    <span>{t("organizations.projectCount", { count: org.project_count })}</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </GlassCard>

        {/* Right: Org detail */}
        <div className="lg:col-span-2 space-y-4">
          {!selectedOrg ? (
            <StatusDisplay variant="empty" title={t("organizations.selectOrg")} description={t("organizations.selectOrgDesc")} />
          ) : (
            <>
              {/* 组织信息 */}
              <GlassCard className="p-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="text-lg font-semibold">{selectedOrg?.name}</h3>
                    {selectedOrg?.description && (
                      <p className="text-sm text-muted-foreground mt-1">{selectedOrg.description}</p>
                    )}
                    <div className="flex items-center gap-3 mt-2 text-xs text-muted-foreground">
                      <span className="flex items-center gap-1">
                        slug: <code className="bg-muted/50 px-1 rounded">{selectedOrg?.slug}</code>
                        <button
                          className="hover:text-foreground"
                          onClick={() => navigator.clipboard.writeText(selectedOrg?.slug ?? "")}
                        >
                          <Copy className="size-3" />
                        </button>
                      </span>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <GlassButton
                      glassVariant="outlined" size="sm"
                      onClick={() => setInviteOpen(true)}
                    >
                      <UserPlus className="size-3.5 mr-1" />{t("organizations.invite")}
                    </GlassButton>
                    <GlassButton
                      glassVariant="outlined" size="sm"
                      onClick={() => setAddMemberOpen(true)}
                    >
                      <Plus className="size-3.5 mr-1" />{t("organizations.addMember")}
                    </GlassButton>
                    <GlassButton
                      glassVariant="outlined" size="sm"
                      onClick={() => {
                        setEditName(selectedOrg?.name ?? "");
                        setEditDesc(selectedOrg?.description ?? "");
                        setEditOpen(true);
                      }}
                    >
                      {t("common.edit")}
                    </GlassButton>
                    <GlassButton
                      glassVariant="ghost" size="sm"
                      className="text-destructive"
                      onClick={() => {
                        if (confirm(t("organizations.leaveConfirm"))) leaveMutation.mutate(selectedOrg!.id);
                      }}
                    >
                      <LogOut className="size-3.5" />
                    </GlassButton>
                    {selectedOrg?.role === "admin" && (
                      <GlassButton
                        glassVariant="ghost" size="sm"
                        className="text-destructive"
                        disabled={deleteMutation.isPending}
                        onClick={() => {
                          if (confirm(t("organizations.deleteOrgConfirm", { name: selectedOrg!.name }))) {
                            deleteMutation.mutate(selectedOrg!.id);
                          }
                        }}
                      >
                        {deleteMutation.isPending ? <Loader2 className="size-3.5 animate-spin" /> : <Trash2 className="size-3.5" />}
                      </GlassButton>
                    )}
                  </div>
                </div>
              </GlassCard>

              {/* Members */}
              <GlassCard className="p-4">
                <h4 className="text-sm font-medium text-muted-foreground mb-3">{t("organizations.members")}</h4>
                {members.isLoading ? (
                  <GlassSkeleton variant="text" lines={3} />
                ) : members.error ? (
                  <StatusDisplay variant="error" description={members.error.message} />
                ) : !members.data?.length ? (
                  <StatusDisplay variant="empty" title={t("organizations.noMembers")} description="" />
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t("organizations.table.username")}</TableHead>
                        <TableHead>{t("organizations.table.email")}</TableHead>
                        <TableHead>{t("organizations.table.role")}</TableHead>
                        <TableHead>{t("organizations.table.joinedAt")}</TableHead>
                        <TableHead>{t("organizations.table.actions")}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {members.data.map((m: OrganizationMemberResponse) => (
                        <TableRow key={m.id}>
                          <TableCell className="font-medium">{m.username}</TableCell>
                          <TableCell>{m.email}</TableCell>
                          <TableCell>
                            <GlassBadge variant={ROLE_VARIANTS[m.role] ?? "neutral"}>
                              {ROLE_LABELS[m.role] ?? m.role}
                            </GlassBadge>
                          </TableCell>
                          <TableCell className="text-xs">{m.joined_at?.slice(0, 10)}</TableCell>
                          <TableCell>
                            <GlassButton
                              glassVariant="ghost"
                              size="sm"
                              className="text-destructive"
                              onClick={() => {
                                if (confirm(t("organizations.removeMemberConfirm", { name: m.username }))) removeMutation.mutate(m.id);
                              }}
                            >
                              <Trash2 className="size-3.5" />
                            </GlassButton>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </GlassCard>

              {/* Invitations */}
              <GlassCard className="p-4">
                <h4 className="text-sm font-medium text-muted-foreground mb-3">{t("organizations.pendingInvitations")}</h4>
                {invitations.isLoading ? (
                  <GlassSkeleton variant="text" lines={2} />
                ) : invitations.error ? (
                  <StatusDisplay variant="error" description={invitations.error.message} />
                ) : !Array.isArray(invitations.data) || invitations.data.length === 0 ? (
                  <p className="text-sm text-muted-foreground">{t("organizations.noPendingInvites")}</p>
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t("organizations.table.email")}</TableHead>
                        <TableHead>{t("organizations.table.role")}</TableHead>
                        <TableHead>{t("common.time")}</TableHead>
                        <TableHead>{t("organizations.table.actions")}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {(invitations.data as unknown as Record<string, unknown>[]).map((inv, i) => (
                        <TableRow key={i}>
                          <TableCell>{inv.email as string}</TableCell>
                          <TableCell>{ROLE_LABELS[inv.role as string] ?? (inv.role as string)}</TableCell>
                          <TableCell className="text-xs">{(inv.created_at as string)?.slice(0, 10)}</TableCell>
                          <TableCell>
                            <GlassButton
                              glassVariant="ghost" size="sm" className="text-destructive"
                              onClick={() => deleteInviteMutation.mutate(inv.id as number)}
                            >
                              <Trash2 className="size-3.5" />
                            </GlassButton>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </GlassCard>
            </>
          )}
        </div>
      </div>

      {/* Create Org Modal */}
      <GlassModal
        open={createOpen} onOpenChange={setCreateOpen}
        title={t("organizations.createOrg")}
        footer={
          <div className="flex items-center gap-2">
            <GlassButton glassVariant="outlined" size="sm" onClick={() => setCreateOpen(false)}>
              {t("common.cancel")}
            </GlassButton>
            <GlassButton
              glassVariant="filled" size="sm"
              disabled={createMutation.isPending || !orgName.trim()}
              onClick={() => {
                const slug = orgSlug.trim() || orgName.trim().toLowerCase().replace(/\s+/g, "-").replace(/[^a-z0-9-]/g, "");
                createMutation.mutate({ name: orgName.trim(), slug, description: orgDesc.trim() || undefined });
              }}
            >
              {createMutation.isPending ? <Loader2 className="size-4 mr-1 animate-spin" /> : null}
              {t("common.create")}
            </GlassButton>
          </div>
        }
      >
        <div className="space-y-4">
          {formError && <div className="p-2.5 rounded-lg bg-destructive/10 text-destructive text-sm">{formError}</div>}
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("organizations.form.name")}</label>
            <GlassInput value={orgName} onChange={(e) => setOrgName(e.target.value)} placeholder={t("organizations.placeholders.orgName")} />
          </div>
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("organizations.form.slug")}</label>
            <GlassInput value={orgSlug} onChange={(e) => setOrgSlug(e.target.value)} placeholder={t("organizations.placeholders.slug")} />
          </div>
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("organizations.form.description")}</label>
            <GlassInput value={orgDesc} onChange={(e) => setOrgDesc(e.target.value)} placeholder={t("organizations.placeholders.description")} />
          </div>
        </div>
      </GlassModal>

      {/* Invite Modal */}
      <GlassModal
        open={inviteOpen} onOpenChange={setInviteOpen}
        title={t("organizations.inviteMember")}
        footer={
          <div className="flex items-center gap-2">
            <GlassButton glassVariant="outlined" size="sm" onClick={() => setInviteOpen(false)}>
              {t("common.cancel")}
            </GlassButton>
            <GlassButton
              glassVariant="filled" size="sm"
              disabled={inviteMutation.isPending || !inviteEmail.trim()}
              onClick={() => inviteMutation.mutate({ email: inviteEmail.trim(), role: inviteRole })}
            >
              {inviteMutation.isPending ? <Loader2 className="size-4 mr-1 animate-spin" /> : null}
              {t("organizations.sendInvite")}
            </GlassButton>
          </div>
        }
      >
        <div className="space-y-4">
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("organizations.form.email")}</label>
            <GlassInput value={inviteEmail} onChange={(e) => setInviteEmail(e.target.value)} placeholder={t("organizations.placeholders.email")} />
          </div>
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("organizations.form.role")}</label>
            <Select value={inviteRole} onValueChange={(v) => setInviteRole(v ?? "member")}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                {Object.entries(ROLE_LABELS).map(([k, v]) => (
                  <SelectItem key={k} value={k}>{v}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>
      </GlassModal>

      {/* Add Member Modal */}
      <GlassModal
        open={addMemberOpen} onOpenChange={setAddMemberOpen}
        title={t("organizations.addMember")}
        footer={
          <div className="flex items-center gap-2">
            <GlassButton glassVariant="outlined" size="sm" onClick={() => setAddMemberOpen(false)}>
              {t("common.cancel")}
            </GlassButton>
            <GlassButton
              glassVariant="filled" size="sm"
              disabled={addMemberMutation.isPending || !addMemberEmail.trim()}
              onClick={() => addMemberMutation.mutate({ email: addMemberEmail.trim(), role: addMemberRole })}
            >
              {addMemberMutation.isPending ? <Loader2 className="size-4 mr-1 animate-spin" /> : null}
              {t("organizations.add")}
            </GlassButton>
          </div>
        }
      >
        <div className="space-y-4">
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("organizations.form.email")}</label>
            <GlassInput value={addMemberEmail} onChange={(e) => setAddMemberEmail(e.target.value)} placeholder={t("organizations.placeholders.email")} />
          </div>
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("organizations.form.role")}</label>
            <Select value={addMemberRole} onValueChange={(v) => setAddMemberRole(v ?? "member")}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                {Object.entries(ROLE_LABELS).map(([k, v]) => (
                  <SelectItem key={k} value={k}>{v}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>
      </GlassModal>

      {/* Edit Org Modal */}
      <GlassModal
        open={editOpen} onOpenChange={setEditOpen}
        title={t("organizations.editOrg")}
        footer={
          <div className="flex items-center gap-2">
            <GlassButton glassVariant="outlined" size="sm" onClick={() => setEditOpen(false)}>
              {t("common.cancel")}
            </GlassButton>
            <GlassButton
              glassVariant="filled" size="sm"
              disabled={updateMutation.isPending || !editName.trim()}
              onClick={() => updateMutation.mutate({
                name: editName.trim(),
                description: editDesc.trim() || undefined,
              })}
            >
              {updateMutation.isPending ? <Loader2 className="size-4 mr-1 animate-spin" /> : null}
              {t("common.save")}
            </GlassButton>
          </div>
        }
      >
        <div className="space-y-4">
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("organizations.form.name")}</label>
            <GlassInput value={editName} onChange={(e) => setEditName(e.target.value)} placeholder={t("organizations.placeholders.orgName")} />
          </div>
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("organizations.form.description")}</label>
            <GlassInput value={editDesc} onChange={(e) => setEditDesc(e.target.value)} placeholder={t("organizations.placeholders.description")} />
          </div>
        </div>
      </GlassModal>
    </div>
  );
}
