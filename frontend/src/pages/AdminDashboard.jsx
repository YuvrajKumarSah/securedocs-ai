import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../services/api";

import {
  LoadingState,
  Alert,
  EmptyState,
  StatusBadge,
} from "../components/ui/Feedback";

const tabs = ["Overview", "Documents", "Users", "Permissions", "Audit Logs"];

function formatBytes(bytes) {
  if (bytes == null) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatDate(value) {
  if (!value) return "—";
  return new Date(value).toLocaleDateString();
}

export default function AdminDashboard() {
  const { user, token, logout } = useAuth();

  const [activeTab, setActiveTab] = useState("Overview");
  const [stats, setStats] = useState(null);
  const [users, setUsers] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [roles, setRoles] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [loadingAuditLogs, setLoadingAuditLogs] = useState(false);

  const [selectedFile, setSelectedFile] = useState(null);
  const [uploading, setUploading] = useState(false);

  const [processingDocumentId, setProcessingDocumentId] = useState(null);
  const [deletingDocumentId, setDeletingDocumentId] = useState(null);


  const [roleDrafts, setRoleDrafts] = useState({});
  const [selectedDocumentId, setSelectedDocumentId] = useState("");
  const [permissions, setPermissions] = useState([]);

  const [targetType, setTargetType] = useState("user");
  const [targetId, setTargetId] = useState("");
  const [permissionLevel, setPermissionLevel] = useState("read");
  const [savingPermission, setSavingPermission] = useState(false);

  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  async function loadDashboard() {
    setError("");

    try {
      const [statsData, usersData, documentsData, rolesData] =
        await Promise.all([
          apiRequest("/admin/dashboard/stats", {}, token),
          apiRequest("/admin/users", {}, token),
          apiRequest("/admin/documents", {}, token),
          apiRequest("/admin/roles", {}, token),
        ]);

      setStats(statsData);
      setUsers(usersData.users || []);
      setDocuments(documentsData.documents || []);
      setRoles(rolesData.roles || []);

      
setSelectedDocumentId((current) => {
  const availableDocuments = documentsData.documents || [];

  const currentDocumentStillExists = availableDocuments.some(
    (doc) => String(doc.id) === String(current),
  );

  if (currentDocumentStillExists) {
    return current;
  }

  return availableDocuments[0]?.id ? String(availableDocuments[0].id) : "";
});

    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (token) loadDashboard();
  }, [token]);

  async function uploadDocument(event) {
    event.preventDefault();

    if (!selectedFile) {
      setError("Choose a PDF or XLSX file first.");
      return;
    }

    const formData = new FormData();
    formData.append("file", selectedFile);

    setUploading(true);
    setError("");
    setMessage("");

    try {
      await apiRequest(
        "/documents/upload",
        {
          method: "POST",
          body: formData,
        },
        token,
      );

      setMessage("Document uploaded successfully.");
      setSelectedFile(null);
      event.target.reset();

      await loadDashboard();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  }



async function processAndIndexDocument(documentId) {
  setProcessingDocumentId(documentId);
  setError("");
  setMessage("");

  try {
    const result = await apiRequest(
      `/documents/${documentId}/process-index`,
      {
        method: "POST",
      },
      token,
    );

    setMessage(`${result.file_name} was processed and indexed successfully.`);

    await loadDashboard();
  } catch (err) {
    setError(err.message || "Document processing failed.");
    await loadDashboard();
  } finally {
    setProcessingDocumentId(null);
  }
}





async function deleteDocument(doc) {
  const confirmed = window.confirm(
    `Are you sure you want to delete "${doc.file_name}"?\n\n` +
      "This will permanently remove the uploaded file, " +
      "extracted text, chunks, vector embeddings, and document metadata.",
  );

  if (!confirmed) {
    return;
  }

  setDeletingDocumentId(doc.id);
  setError("");
  setMessage("");

  try {
    await apiRequest(
      `/documents/${doc.id}`,
      {
        method: "DELETE",
      },
      token,
    );

    setMessage(`${doc.file_name} was deleted successfully.`);

    // If this document was selected in Permissions,
    // clear the selection before refreshing.
    if (String(selectedDocumentId) === String(doc.id)) {
      setSelectedDocumentId("");
      setPermissions([]);
    }

    await loadDashboard();
  } catch (err) {
    setError(err.message || "Document deletion failed.");

    await loadDashboard();
  } finally {
    setDeletingDocumentId(null);
  }
}





  async function updateUserRole(userId) {
    const roleName =
      roleDrafts[userId] ||
      users.find((item) => item.id === userId)?.role_name;

    if (!roleName) {
      setError("Choose a role first.");
      return;
    }

    setError("");
    setMessage("");

    try {
      await apiRequest(
        `/admin/users/${userId}/role`,
        {
          method: "POST",
          body: JSON.stringify({
            role_name: roleName,
          }),
        },
        token,
      );

      setMessage("User role updated.");
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    }
  }

  async function loadPermissions(documentId) {
    if (!documentId) {
      setPermissions([]);
      return;
    }

    try {
      const data = await apiRequest(
        `/admin/documents/${documentId}/permissions`,
        {},
        token,
      );

      setPermissions(data.permissions || []);
    } catch (err) {
      setError(err.message);
      setPermissions([]);
    }
  }

  useEffect(() => {
    if (token && selectedDocumentId) {
      loadPermissions(selectedDocumentId);
    }
  }, [token, selectedDocumentId]);

  useEffect(() => {
    if (token && activeTab === "Audit Logs") {
      loadAuditLogs();
    }
  }, [token, activeTab]);

async function loadAuditLogs() {
  setLoadingAuditLogs(true);
  setError("");

  try {
    const data = await apiRequest("/admin/audit-logs", {}, token);

    setAuditLogs(data.audit_logs || []);
  } catch (err) {
    setError(err.message);
  } finally {
    setLoadingAuditLogs(false);
  }
}


  async function grantPermission(event) {
    event.preventDefault();

    if (!selectedDocumentId || !targetId) {
      setError("Select a document and a user or role.");
      return;
    }

    const payload = {
      permission: permissionLevel,
    };

    if (targetType === "user") {
      payload.user_id = Number(targetId);
    } else {
      payload.role_id = Number(targetId);
    }

    setSavingPermission(true);
    setError("");
    setMessage("");

    try {
      await apiRequest(
        `/admin/documents/${selectedDocumentId}/permissions`,
        {
          method: "POST",
          body: JSON.stringify(payload),
        },
        token,
      );

      setMessage("Permission saved.");
      setTargetId("");
      await loadPermissions(selectedDocumentId);
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingPermission(false);
    }
  }

  async function revokePermission(permissionId) {
    setError("");
    setMessage("");

    try {
      await apiRequest(
        `/admin/documents/${selectedDocumentId}/permissions/${permissionId}`,
        {
          method: "DELETE",
        },
        token,
      );

      setMessage("Permission revoked.");
      await loadPermissions(selectedDocumentId);
    } catch (err) {
      setError(err.message);
    }
  }

  const roleName = user?.role?.name || user?.role_name || "Admin";

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <LoadingState label="Loading Admin dashboard..." />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="flex flex-wrap items-center justify-between gap-4 bg-slate-950 px-6 py-4 text-white">
        <div>
          <h1 className="text-xl font-bold">SecureDocs AI</h1>
          <p className="text-sm text-slate-300">Administration</p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <span className="text-sm">
            {user?.full_name || user?.email} · {roleName}
          </span>

          <Link
            to="/dashboard"
            className="rounded-lg bg-slate-800 px-3 py-2 text-sm hover:bg-slate-700"
          >
            Main dashboard
          </Link>

          <button
            onClick={logout}
            className="rounded-lg bg-slate-800 px-3 py-2 text-sm hover:bg-slate-700"
          >
            Logout
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        <div className="mb-6">
          <h2 className="text-3xl font-bold">Admin Dashboard</h2>
          <p className="mt-2 text-slate-500">
            Manage company users, documents, and access permissions.
          </p>
        </div>

        <nav className="mb-6 flex flex-wrap gap-2">
          {tabs.map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`rounded-lg px-4 py-2 text-sm font-medium ${
                activeTab === tab
                  ? "bg-blue-700 text-white"
                  : "bg-white text-slate-700 hover:bg-slate-200"
              }`}
            >
              {tab}
            </button>
          ))}
        </nav>

        {error && (
          <div className="mb-4">
            <Alert type="error">{error}</Alert>
          </div>
        )}

        {message && (
          <div className="mb-4">
            <Alert type="success">{message}</Alert>
          </div>
        )}

        {activeTab === "Overview" && (
          <section>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard label="Total users" value={stats?.total_users ?? "—"} />
              <StatCard
                label="Active users"
                value={stats?.active_users ?? "—"}
              />
              <StatCard
                label="Total documents"
                value={stats?.total_documents ?? "—"}
              />
              <StatCard
                label="Chunked documents"
                value={stats?.document_status_counts?.chunked ?? 0}
              />
            </div>

            <div className="mt-6 rounded-2xl bg-white p-6 shadow-sm">
              <h3 className="text-lg font-semibold">
                Document processing status
              </h3>

              <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {Object.entries(stats?.document_status_counts || {}).map(
                  ([status, count]) => (
                    <div
                      key={status}
                      className="rounded-xl border border-slate-200 p-4"
                    >
                      <p className="text-sm capitalize text-slate-500">
                        {status}
                      </p>
                      <p className="mt-1 text-2xl font-bold">{count}</p>
                    </div>
                  ),
                )}

                {!Object.keys(stats?.document_status_counts || {}).length && (
                  <p className="text-sm text-slate-500">
                    No documents have been uploaded yet.
                  </p>
                )}
              </div>
            </div>
          </section>
        )}

        {activeTab === "Documents" && (
          <section className="space-y-6">
            <form
              onSubmit={uploadDocument}
              className="rounded-2xl bg-white p-6 shadow-sm"
            >
              <h3 className="text-lg font-semibold">Upload company document</h3>

              <p className="mt-1 text-sm text-slate-500">
                PDF or XLSX · Maximum file size 10 MB
              </p>

              <div className="mt-4 flex flex-wrap items-center gap-3">
                <input
                  type="file"
                  accept=".pdf,.xlsx"
                  onChange={(event) =>
                    setSelectedFile(event.target.files?.[0] || null)
                  }
                  className="block w-full max-w-lg rounded-lg border border-slate-300 bg-white p-2 text-sm"
                />

                <button
                  type="submit"
                  disabled={uploading}
                  className="inline-flex items-center justify-center gap-2 rounded-lg bg-blue-700 px-5 py-2.5 font-medium text-white hover:bg-blue-800 disabled:opacity-50"
                >
                  {uploading && (
                    <span className="sd-spinner" aria-hidden="true" />
                  )}

                  {uploading ? "Uploading..." : "Upload"}
                </button>
              </div>
            </form>

            <div className="overflow-x-auto rounded-2xl bg-white shadow-sm">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-slate-600">
                  <tr>
                    <th className="p-4">Document</th>
                    <th className="p-4">Uploaded by</th>
                    <th className="p-4">Type</th>
                    <th className="p-4">Size</th>
                    <th className="p-4">Date</th>
                    <th className="p-4">Status</th>
                    <th className="p-4">Actions</th>
                  </tr>
                </thead>

                <tbody>
                  {documents.map((doc) => (
                    <tr key={doc.id} className="border-t">
                      <td className="p-4">
                        <p className="font-medium">{doc.title}</p>
                        <p className="text-xs text-slate-500">
                          {doc.file_name}
                        </p>
                      </td>
                      <td className="p-4">
                        {doc.uploader_name || `User ${doc.uploaded_by}`}
                      </td>
                      <td className="p-4">{doc.file_type || "—"}</td>
                      <td className="p-4">{formatBytes(doc.file_size)}</td>
                      <td className="p-4">{formatDate(doc.created_at)}</td>
                      <td className="p-4">
                        <StatusBadge status={doc.processing_status} />
                      </td>

                      <td className="p-4">
                        <div className="flex flex-wrap items-center gap-2">
                          <button
                            type="button"
                            onClick={() => processAndIndexDocument(doc.id)}
                            disabled={
                              processingDocumentId !== null ||
                              deletingDocumentId !== null
                            }
                            className="inline-flex items-center gap-2 whitespace-nowrap rounded-lg bg-blue-700 px-3 py-2 text-xs font-medium text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-50"
                          >
                            {processingDocumentId === doc.id ? (
                              <>
                                <span
                                  className="sd-spinner"
                                  aria-hidden="true"
                                />
                                Processing...
                              </>
                            ) : doc.processing_status === "indexed" ? (
                              "Reprocess"
                            ) : (
                              "Process & Index"
                            )}
                          </button>

                          <button
                            type="button"
                            onClick={() => deleteDocument(doc)}
                            disabled={
                              processingDocumentId !== null ||
                              deletingDocumentId !== null
                            }
                            className="inline-flex items-center gap-2 whitespace-nowrap rounded-lg border border-red-200 px-3 py-2 text-xs font-medium text-red-700 hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-50"
                          >
                            {deletingDocumentId === doc.id ? (
                              <>
                                <span
                                  className="sd-spinner"
                                  aria-hidden="true"
                                />
                                Deleting...
                              </>
                            ) : (
                              "Delete"
                            )}
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}

                  {!documents.length && (
                    <tr>
                      <td
                        colSpan="7"
                        className="p-6 text-center text-slate-500"
                      >
                        No documents found.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        )}

        {activeTab === "Users" && (
          <section className="overflow-x-auto rounded-2xl bg-white shadow-sm">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-slate-600">
                <tr>
                  <th className="p-4">User</th>
                  <th className="p-4">Email</th>
                  <th className="p-4">Current role</th>
                  <th className="p-4">Status</th>
                  <th className="p-4">Change role</th>
                </tr>
              </thead>

              <tbody>
                {users.map((item) => (
                  <tr key={item.id} className="border-t">
                    <td className="p-4 font-medium">{item.full_name}</td>
                    <td className="p-4">{item.email}</td>
                    <td className="p-4">{item.role_name || "—"}</td>
                    <td className="p-4">
                      {item.is_active ? "Active" : "Inactive"}
                    </td>
                    <td className="p-4">
                      <div className="flex flex-wrap gap-2">
                        <select
                          value={roleDrafts[item.id] || item.role_name || ""}
                          disabled={item.id === user?.id}
                          onChange={(event) =>
                            setRoleDrafts((old) => ({
                              ...old,
                              [item.id]: event.target.value,
                            }))
                          }
                          className="rounded-lg border border-slate-300 p-2 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                          {roles.map((role) => (
                            <option key={role.id} value={role.name}>
                              {role.name}
                            </option>
                          ))}
                        </select>

                        <button
                          onClick={() => updateUserRole(item.id)}
                          disabled={item.id === user?.id}
                          className="rounded-lg bg-blue-700 px-3 py-2 text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                          Save
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}

                {!users.length && (
                  <tr>
                    <td colSpan="5" className="p-6 text-center text-slate-500">
                      No users found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </section>
        )}

        {activeTab === "Permissions" && (
          <section className="space-y-6">
            <div className="rounded-2xl bg-white p-6 shadow-sm">
              <h3 className="text-lg font-semibold">
                Manage document permissions
              </h3>

              <form
                onSubmit={grantPermission}
                className="mt-4 grid gap-4 md:grid-cols-2"
              >
                <label className="text-sm">
                  <span className="mb-1 block font-medium">Document</span>
                  <select
                    value={selectedDocumentId}
                    onChange={(event) =>
                      setSelectedDocumentId(event.target.value)
                    }
                    className="w-full rounded-lg border border-slate-300 p-3"
                    required
                  >
                    <option value="">Select document</option>
                    {documents.map((doc) => (
                      <option key={doc.id} value={doc.id}>
                        {doc.title} (ID {doc.id})
                      </option>
                    ))}
                  </select>
                </label>

                <label className="text-sm">
                  <span className="mb-1 block font-medium">Grant to</span>
                  <select
                    value={targetType}
                    onChange={(event) => {
                      setTargetType(event.target.value);
                      setTargetId("");
                    }}
                    className="w-full rounded-lg border border-slate-300 p-3"
                  >
                    <option value="user">Specific user</option>
                    <option value="role">Role / department</option>
                  </select>
                </label>

                <label className="text-sm">
                  <span className="mb-1 block font-medium">
                    {targetType === "user" ? "User" : "Role"}
                  </span>
                  <select
                    value={targetId}
                    onChange={(event) => setTargetId(event.target.value)}
                    className="w-full rounded-lg border border-slate-300 p-3"
                    required
                  >
                    <option value="">Select target</option>

                    {targetType === "user"
                      ? users.map((item) => (
                          <option key={item.id} value={item.id}>
                            {item.full_name} — {item.email}
                          </option>
                        ))
                      : roles.map((role) => (
                          <option key={role.id} value={role.id}>
                            {role.name}
                          </option>
                        ))}
                  </select>
                </label>

                <label className="text-sm">
                  <span className="mb-1 block font-medium">Permission</span>
                  <select
                    value={permissionLevel}
                    onChange={(event) => setPermissionLevel(event.target.value)}
                    className="w-full rounded-lg border border-slate-300 p-3"
                  >
                    <option value="read">Read</option>
                    <option value="write">Write</option>
                    <option value="delete">Delete</option>
                  </select>
                </label>

                <div className="md:col-span-2">
                  <button
                    type="submit"
                    disabled={savingPermission}
                    className="rounded-lg bg-blue-700 px-5 py-3 font-medium text-white hover:bg-blue-800 disabled:opacity-50"
                  >
                    {savingPermission ? "Saving..." : "Grant permission"}
                  </button>
                </div>
              </form>
            </div>

            <div className="rounded-2xl bg-white p-6 shadow-sm">
              <h3 className="text-lg font-semibold">Current permissions</h3>

              <div className="mt-4 space-y-3">
                {permissions.map((item) => {
                  const target =
                    item.user_id != null
                      ? users.find((u) => u.id === item.user_id)
                      : roles.find((r) => r.id === item.role_id);

                  const targetLabel =
                    item.user_id != null
                      ? target?.email || `User ID ${item.user_id}`
                      : target?.name || `Role ID ${item.role_id}`;

                  return (
                    <div
                      key={item.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 p-4"
                    >
                      <div>
                        <p className="font-medium">{targetLabel}</p>
                        <p className="text-sm capitalize text-slate-500">
                          {item.permission} · Permission ID {item.id}
                        </p>
                      </div>

                      <button
                        onClick={() => revokePermission(item.id)}
                        className="rounded-lg border border-red-200 px-3 py-2 text-sm font-medium text-red-700 hover:bg-red-50"
                      >
                        Revoke
                      </button>
                    </div>
                  );
                })}

                {!permissions.length && (
                  <p className="text-sm text-slate-500">
                    No permissions assigned to this document.
                  </p>
                )}
              </div>
            </div>
          </section>
        )}

        {activeTab === "Audit Logs" && (
          <section className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-lg font-semibold">Security audit logs</h2>

                <p className="text-sm text-slate-500">
                  Review recent authentication and document security events.
                </p>
              </div>

              <button
                onClick={loadAuditLogs}
                disabled={loadingAuditLogs}
                className="rounded-lg bg-blue-700 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
              >
                {loadingAuditLogs ? "Refreshing..." : "Refresh"}
              </button>
            </div>

            {loadingAuditLogs ? (
              <LoadingState />
            ) : auditLogs.length === 0 ? (
              <EmptyState message="No audit events recorded yet." />
            ) : (
              <div className="overflow-x-auto rounded-xl bg-white shadow-sm">
                <table className="w-full text-left text-sm">
                  <thead className="bg-slate-100 text-slate-600">
                    <tr>
                      <th className="p-3">Time</th>
                      <th className="p-3">User ID</th>
                      <th className="p-3">Action</th>
                      <th className="p-3">Resource</th>
                      <th className="p-3">Details</th>
                    </tr>
                  </thead>

                  <tbody>
                    {auditLogs.map((log) => (
                      <tr key={log.id} className="border-t">
                        <td className="whitespace-nowrap p-3">
                          {log.created_at
                            ? new Date(log.created_at).toLocaleString()
                            : "—"}
                        </td>

                        <td className="p-3">{log.user_id ?? "Unknown"}</td>

                        <td className="p-3">{log.action}</td>

                        <td className="p-3">{log.resource || "—"}</td>

                        <td className="max-w-md p-3">{log.details || "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        )}
      </main>
    </div>
  );
}

function StatCard({ label, value }) {
  return (
    <div className="rounded-2xl bg-white p-6 shadow-sm">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-2 text-3xl font-bold text-slate-900">{value}</p>
    </div>
  );
}
