import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import { orgApi } from "@/services/api";
import { PageMeta } from "@/components/page-meta";
import { AppleCard } from "@/components/ui/apple-card";
import { AppleButton } from "@/components/ui/apple-button";
import { AppleInput } from "@/components/ui/apple-input";
import { AppleBadge } from "@/components/ui/apple-badge";
import { AppleModal } from "@/components/ui/apple-modal";
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { StatusDisplay } from "@/components/status-display";
import { EmptyState } from "@/components/empty-state";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { cn } from "@/lib/utils";
import { notify } from "@/lib/toast";
import { Plus, Trash2, UserPlus, LogOut, Loader2, Building2, Copy, Users } from "lucide-react";
import type { OrganizationResponse, OrganizationMemberResponse, InvitationItem } from "@/types/api";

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
  const [editOpen, setEditOpen] = useState(false);

  const [orgName, setOrgName] = useState("");
  const [orgDesc, setOrgDesc] = useState("");
  const [orgSlug, setOrgSlug] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("viewer");
  const [addMemberEmail, setAddMemberEmail] = useState("");
  const [addMemberRole, setAddMemberRole] = useState("viewer");
  const [formError, setFormError] = useState("");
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
      notify.success(t("organizations.notify.created"));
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
      notify.success(t("organizations.notify.invitationSent"));
      setInviteOpen(false);
      setInviteEmail(""); setInviteRole("viewer");
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "发送邀请失败"),
  });

  const addMemberMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => orgApi.addMember(selectedOrgId!, body as unknown as import("@/types/api").OrgAddMemberRequest),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["orgMembers", selectedOrgId] });
      notify.success(t("organizations.notify.memberAdded"));
      setAddMemberOpen(false);
      setAddMemberEmail(""); setAddMemberRole("viewer");
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "添加成员失败"),
  });

  const removeMutation = useMutation({
    mutationFn: (memberId: number) => orgApi.removeMember(selectedOrgId!, memberId),
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ["orgMembers", selectedOrgId] }); notify.success(t("organizations.notify.memberRemoved")); },
    onError: (err) => notify.error(err instanceof Error ? err.message : "移除成员失败"),
  });

  const leaveMutation = useMutation({
    mutationFn: (orgId: number) => orgApi.leave(orgId),
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ["organizations"] }); notify.success(t("organizations.notify.leftOrg")); },
    onError: (err) => notify.error(err instanceof Error ? err.message : "离开组织失败"),
  });

  const deleteMutation = useMutation({
    mutationFn: (orgId: number) => orgApi.delete(orgId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["organizations"] });
      notify.success(t("organizations.notify.deleted"));
      setSelectedOrgId(null);
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "删除组织失败"),
  });

  const updateMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => orgApi.update(selectedOrgId!, body as unknown as import("@/types/api").OrgUpdateRequest),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["organizations"] });
      notify.success(t("organizations.notify.updated"));
      setEditOpen(false);
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "更新组织失败"),
  });

  const deleteInviteMutation = useMutation({
    mutationFn: (invitationId: number) => orgApi.deleteInvitation(selectedOrgId!, invitationId),
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ["orgInvitations", selectedOrgId] }); notify.success(t("organizations.notify.invitationRevoked")); },
    onError: (err) => notify.error(err instanceof Error ? err.message : "撤销邀请失败"),
  });

  return (
    <motion.div
      className="space-y-6"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
    >
      <PageMeta titleKey="pageTitle.organizations" />

      {/* ── 页面标题 + 操作 ── */}
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <h1 className="text-display" style={{ color: "var(--text-primary)" }}>
            {t("nav.organizations")}
          </h1>
          <p className="text-body mt-1" style={{ color: "var(--text-tertiary)" }}>
            {orgs.data?.length ?? 0} {t("organizations.orgList")}
          </p>
        </div>
        <AppleButton variant="filled" size="sm" onClick={() => setCreateOpen(true)}>
          <Plus className="size-4 mr-1" />{t("organizations.createOrg")}
        </AppleButton>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* ── 左侧：组织列表 ── */}
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3, delay: 0.05, ease: [0.25, 0.1, 0.25, 1] }}
          className="lg:col-span-1"
        >
          <AppleCard className="p-4">
            <h4 className="text-caption font-medium mb-3 flex items-center gap-1.5" style={{ color: "var(--text-secondary)" }}>
              <Building2 className="size-3.5" />
              {t("organizations.orgList")}
            </h4>
            {orgs.isLoading ? (
              <AppleSkeleton variant="text" lines={5} />
            ) : orgs.error ? (
              <StatusDisplay variant="error" description={orgs.error.message} onAction={() => orgs.refetch()} />
            ) : !orgs.data?.length ? (
              <EmptyState icon={Building2} title={t("organizations.noOrgs")} />
            ) : (
              <div className="space-y-1">
                {orgs.data.map((org: OrganizationResponse) => (
                  <button
                    key={org.id}
                    onClick={() => setSelectedOrgId(org.id)}
                    className={cn(
                      "w-full text-left p-3 rounded-lg transition-all duration-200",
                      selectedOrgId === org.id
                        ? "bg-[var(--brand-accent)]/10 border border-[var(--brand-accent)]/20"
                        : "hover:bg-[var(--secondary)]/40 border border-transparent",
                    )}
                  >
                    <div className="flex items-center gap-2">
                      <Building2 className="size-4 shrink-0" style={{ color: "var(--text-tertiary)" }} />
                      <span className="text-body font-semibold truncate" style={{ color: "var(--text-primary)" }}>{org.name}</span>
                      <AppleBadge variant={ROLE_VARIANTS[org.role] ?? "neutral"} className="ml-auto shrink-0">
                        {ROLE_LABELS[org.role] ?? org.role}
                      </AppleBadge>
                    </div>
                    <div className="flex gap-3 mt-1.5 text-caption" style={{ color: "var(--text-tertiary)" }}>
                      <span className="flex items-center gap-1">
                        <Users className="size-3" />
                        {t("organizations.memberCount", { count: org.member_count })}
                      </span>
                      <span>{t("organizations.projectCount", { count: org.project_count })}</span>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </AppleCard>
        </motion.div>

        {/* ── 右侧：组织详情 ── */}
        <div className="lg:col-span-2 space-y-4">
          {!selectedOrg ? (
            <motion.div
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.3, delay: 0.1, ease: [0.25, 0.1, 0.25, 1] }}
              className="rounded-2xl p-10 text-center"
              style={{ background: "var(--bg-surface)", border: "1px solid var(--border-subtle)" }}
            >
              <div className="size-14 rounded-2xl mx-auto mb-4 flex items-center justify-center" style={{ background: "var(--secondary)" }}>
                <Building2 className="size-7" style={{ color: "var(--text-tertiary)" }} strokeWidth={1.5} />
              </div>
              <h3 className="text-title2 mb-1" style={{ color: "var(--text-primary)" }}>
                {t("organizations.selectOrg")}
              </h3>
              <p className="text-body" style={{ color: "var(--text-tertiary)" }}>
                {t("organizations.selectOrgDesc")}
              </p>
            </motion.div>
          ) : (
            <>
              {/* 组织信息 */}
              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.3, delay: 0.1, ease: [0.25, 0.1, 0.25, 1] }}
              >
                <AppleCard className="p-5">
                  <div className="flex items-start justify-between flex-wrap gap-4">
                    <div className="min-w-0">
                      <h3 className="text-title1 font-bold" style={{ color: "var(--text-primary)" }}>
                        {selectedOrg?.name}
                      </h3>
                      {selectedOrg?.description && (
                        <p className="text-body mt-1" style={{ color: "var(--text-secondary)" }}>
                          {selectedOrg.description}
                        </p>
                      )}
                      <div className="flex items-center gap-3 mt-2 text-caption" style={{ color: "var(--text-tertiary)" }}>
                        <span className="flex items-center gap-1">
                          slug: <code className="px-1 rounded font-mono" style={{ background: "var(--secondary)", color: "var(--text-secondary)" }}>{selectedOrg?.slug}</code>
                          <button
                            className="hover:text-[var(--text-primary)] transition-colors"
                            onClick={() => navigator.clipboard.writeText(selectedOrg?.slug ?? "")}
                          >
                            <Copy className="size-3" />
                          </button>
                        </span>
                      </div>
                    </div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <AppleButton variant="outlined" size="sm" onClick={() => setInviteOpen(true)}>
                        <UserPlus className="size-3.5 mr-1" />{t("organizations.invite")}
                      </AppleButton>
                      <AppleButton variant="outlined" size="sm" onClick={() => setAddMemberOpen(true)}>
                        <Plus className="size-3.5 mr-1" />{t("organizations.addMember")}
                      </AppleButton>
                      <AppleButton variant="outlined" size="sm" onClick={() => {
                        setEditName(selectedOrg?.name ?? "");
                        setEditDesc(selectedOrg?.description ?? "");
                        setEditOpen(true);
                      }}>
                        {t("common.edit")}
                      </AppleButton>
                      <AppleButton
                        variant="ghost" size="sm"
                        style={{ color: "var(--color-danger)" }}
                        onClick={() => { if (confirm(t("organizations.leaveConfirm"))) leaveMutation.mutate(selectedOrg!.id); }}
                      >
                        <LogOut className="size-3.5" />
                      </AppleButton>
                      {selectedOrg?.role === "admin" && (
                        <AppleButton
                          variant="ghost" size="sm"
                          style={{ color: "var(--color-danger)" }}
                          disabled={deleteMutation.isPending}
                          onClick={() => {
                            if (confirm(t("organizations.deleteOrgConfirm", { name: selectedOrg!.name }))) {
                              deleteMutation.mutate(selectedOrg!.id);
                            }
                          }}
                        >
                          {deleteMutation.isPending ? <Loader2 className="size-3.5 animate-spin" /> : <Trash2 className="size-3.5" />}
                        </AppleButton>
                      )}
                    </div>
                  </div>
                </AppleCard>
              </motion.div>

              {/* 成员列表 */}
              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.3, delay: 0.15, ease: [0.25, 0.1, 0.25, 1] }}
              >
                <AppleCard className="p-5">
                  <h4 className="text-caption font-medium mb-3" style={{ color: "var(--text-secondary)" }}>
                    {t("organizations.members")}
                  </h4>
                  {members.isLoading ? (
                    <AppleSkeleton variant="text" lines={3} />
                  ) : members.error ? (
                    <StatusDisplay variant="error" description={members.error.message} />
                  ) : !members.data?.length ? (
                    <EmptyState icon={Building2} title={t("organizations.noMembers")} />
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
                              <AppleBadge variant={ROLE_VARIANTS[m.role] ?? "neutral"}>
                                {ROLE_LABELS[m.role] ?? m.role}
                              </AppleBadge>
                            </TableCell>
                            <TableCell className="text-xs tabular-nums">{m.joined_at?.slice(0, 10)}</TableCell>
                            <TableCell>
                              <AppleButton
                                variant="ghost" size="sm"
                                style={{ color: "var(--color-danger)" }}
                                onClick={() => {
                                  if (confirm(t("organizations.removeMemberConfirm", { name: m.username }))) removeMutation.mutate(m.id);
                                }}
                              >
                                <Trash2 className="size-3.5" />
                              </AppleButton>
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  )}
                </AppleCard>
              </motion.div>

              {/* 待处理邀请 */}
              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.3, delay: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
              >
                <AppleCard className="p-5">
                  <h4 className="text-caption font-medium mb-3" style={{ color: "var(--text-secondary)" }}>
                    {t("organizations.pendingInvitations")}
                  </h4>
                  {invitations.isLoading ? (
                    <AppleSkeleton variant="text" lines={2} />
                  ) : invitations.error ? (
                    <StatusDisplay variant="error" description={invitations.error.message} />
                  ) : !Array.isArray(invitations.data) || invitations.data.length === 0 ? (
                    <p className="text-body" style={{ color: "var(--text-tertiary)" }}>
                      {t("organizations.noPendingInvites")}
                    </p>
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
                        {(invitations.data as InvitationItem[]).map((inv) => (
                          <TableRow key={inv.id}>
                            <TableCell>{inv.email}</TableCell>
                            <TableCell>
                              <AppleBadge variant={ROLE_VARIANTS[inv.role] ?? "neutral"}>
                                {ROLE_LABELS[inv.role] ?? inv.role}
                              </AppleBadge>
                            </TableCell>
                            <TableCell className="text-xs tabular-nums">{inv.created_at?.slice(0, 10)}</TableCell>
                            <TableCell>
                              <AppleButton
                                variant="ghost" size="sm"
                                style={{ color: "var(--color-danger)" }}
                                onClick={() => deleteInviteMutation.mutate(inv.id)}
                              >
                                <Trash2 className="size-3.5" />
                              </AppleButton>
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  )}
                </AppleCard>
              </motion.div>
            </>
          )}
        </div>
      </div>

      {/* ── Create Org Modal ── */}
      <AppleModal
        open={createOpen} onOpenChange={setCreateOpen}
        title={t("organizations.createOrg")}
        footer={
          <div className="flex items-center gap-2">
            <AppleButton variant="outlined" size="sm" onClick={() => setCreateOpen(false)}>{t("common.cancel")}</AppleButton>
            <AppleButton
              variant="filled" size="sm"
              disabled={createMutation.isPending || !orgName.trim()}
              onClick={() => {
                const slug = orgSlug.trim() || orgName.trim().toLowerCase().replace(/\s+/g, "-").replace(/[^a-z0-9-]/g, "");
                createMutation.mutate({ name: orgName.trim(), slug, description: orgDesc.trim() || undefined });
              }}
            >
              {createMutation.isPending ? <Loader2 className="size-4 mr-1 animate-spin" /> : null}
              {t("common.create")}
            </AppleButton>
          </div>
        }
      >
        <div className="space-y-4">
          {formError && (
            <div className="p-2.5 rounded-lg text-caption" style={{ background: "var(--color-danger)14", color: "var(--color-danger)" }}>
              {formError}
            </div>
          )}
          <div className="flex flex-col gap-1.5">
            <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>{t("organizations.form.name")}</label>
            <AppleInput value={orgName} onChange={(e) => setOrgName(e.target.value)} placeholder={t("organizations.placeholders.orgName")} />
          </div>
          <div className="flex flex-col gap-1.5">
            <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>{t("organizations.form.slug")}</label>
            <AppleInput value={orgSlug} onChange={(e) => setOrgSlug(e.target.value)} placeholder={t("organizations.placeholders.slug")} />
          </div>
          <div className="flex flex-col gap-1.5">
            <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>{t("organizations.form.description")}</label>
            <AppleInput value={orgDesc} onChange={(e) => setOrgDesc(e.target.value)} placeholder={t("organizations.placeholders.description")} />
          </div>
        </div>
      </AppleModal>

      {/* ── Invite Modal ── */}
      <AppleModal
        open={inviteOpen} onOpenChange={setInviteOpen}
        title={t("organizations.inviteMember")}
        footer={
          <div className="flex items-center gap-2">
            <AppleButton variant="outlined" size="sm" onClick={() => setInviteOpen(false)}>{t("common.cancel")}</AppleButton>
            <AppleButton
              variant="filled" size="sm"
              disabled={inviteMutation.isPending || !inviteEmail.trim()}
              onClick={() => inviteMutation.mutate({ email: inviteEmail.trim(), role: inviteRole })}
            >
              {inviteMutation.isPending ? <Loader2 className="size-4 mr-1 animate-spin" /> : null}
              {t("organizations.sendInvite")}
            </AppleButton>
          </div>
        }
      >
        <div className="space-y-4">
          <div className="flex flex-col gap-1.5">
            <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>{t("organizations.form.email")}</label>
            <AppleInput value={inviteEmail} onChange={(e) => setInviteEmail(e.target.value)} placeholder={t("organizations.placeholders.email")} />
          </div>
          <div className="flex flex-col gap-1.5">
            <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>{t("organizations.form.role")}</label>
            <Select value={inviteRole} onValueChange={(v) => setInviteRole(v ?? "member")}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                {Object.entries(ROLE_LABELS).map(([k, v]) => <SelectItem key={k} value={k}>{v}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
        </div>
      </AppleModal>

      {/* ── Add Member Modal ── */}
      <AppleModal
        open={addMemberOpen} onOpenChange={setAddMemberOpen}
        title={t("organizations.addMember")}
        footer={
          <div className="flex items-center gap-2">
            <AppleButton variant="outlined" size="sm" onClick={() => setAddMemberOpen(false)}>{t("common.cancel")}</AppleButton>
            <AppleButton
              variant="filled" size="sm"
              disabled={addMemberMutation.isPending || !addMemberEmail.trim()}
              onClick={() => addMemberMutation.mutate({ email: addMemberEmail.trim(), role: addMemberRole })}
            >
              {addMemberMutation.isPending ? <Loader2 className="size-4 mr-1 animate-spin" /> : null}
              {t("organizations.add")}
            </AppleButton>
          </div>
        }
      >
        <div className="space-y-4">
          <div className="flex flex-col gap-1.5">
            <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>{t("organizations.form.email")}</label>
            <AppleInput value={addMemberEmail} onChange={(e) => setAddMemberEmail(e.target.value)} placeholder={t("organizations.placeholders.email")} />
          </div>
          <div className="flex flex-col gap-1.5">
            <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>{t("organizations.form.role")}</label>
            <Select value={addMemberRole} onValueChange={(v) => setAddMemberRole(v ?? "member")}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                {Object.entries(ROLE_LABELS).map(([k, v]) => <SelectItem key={k} value={k}>{v}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
        </div>
      </AppleModal>

      {/* ── Edit Org Modal ── */}
      <AppleModal
        open={editOpen} onOpenChange={setEditOpen}
        title={t("organizations.editOrg")}
        footer={
          <div className="flex items-center gap-2">
            <AppleButton variant="outlined" size="sm" onClick={() => setEditOpen(false)}>{t("common.cancel")}</AppleButton>
            <AppleButton
              variant="filled" size="sm"
              disabled={updateMutation.isPending || !editName.trim()}
              onClick={() => updateMutation.mutate({ name: editName.trim(), description: editDesc.trim() || undefined })}
            >
              {updateMutation.isPending ? <Loader2 className="size-4 mr-1 animate-spin" /> : null}
              {t("common.save")}
            </AppleButton>
          </div>
        }
      >
        <div className="space-y-4">
          <div className="flex flex-col gap-1.5">
            <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>{t("organizations.form.name")}</label>
            <AppleInput value={editName} onChange={(e) => setEditName(e.target.value)} placeholder={t("organizations.placeholders.orgName")} />
          </div>
          <div className="flex flex-col gap-1.5">
            <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>{t("organizations.form.description")}</label>
            <AppleInput value={editDesc} onChange={(e) => setEditDesc(e.target.value)} placeholder={t("organizations.placeholders.description")} />
          </div>
        </div>
      </AppleModal>
    </motion.div>
  );
}
