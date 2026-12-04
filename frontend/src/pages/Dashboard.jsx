import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../services/api";

import {
  LoadingState,
  Alert,
  EmptyState,
  StatusBadge,
} from "../components/ui/Feedback";

function getDocumentType(document) {
  const fileType = (document.file_type || "").toLowerCase();
  const fileName = (document.file_name || "").toLowerCase();

  if (fileType.includes("pdf") || fileName.endsWith(".pdf")) {
    return "PDF";
  }

  if (fileType.includes("spreadsheet") || fileName.endsWith(".xlsx")) {
    return "XLSX";
  }

  return "DOC";
}

function formatDate(value) {
  if (!value) return "—";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "—";
  }

  return date.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

function formatFileSize(bytes) {
  const size = Number(bytes);

  if (!Number.isFinite(size) || size <= 0) {
    return "—";
  }

  if (size < 1024 * 1024) {
    return `${Math.round(size / 1024)} KB`;
  }

  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

export default function Dashboard() {
  const { user, token, logout, loading: authLoading } = useAuth();

  const [documents, setDocuments] = useState([]);
  const [documentsLoading, setDocumentsLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  const roleName = user?.role?.name || user?.role_name || "Unknown";

  const knownDepartments = ["HR", "Finance", "Engineering"];

  const department =
    roleName === "Admin"
      ? "All departments"
      : knownDepartments.includes(roleName)
        ? roleName
        : "Not assigned";

  const isAdmin = roleName === "Admin";

  useEffect(() => {
    let cancelled = false;

    async function loadDocuments() {
      if (!token) {
        setDocuments([]);
        setDocumentsLoading(false);
        return;
      }

      setDocumentsLoading(true);
      setError("");
      setDocuments([]);

      try {
        const response = await apiRequest("/documents/", {}, token);

        if (!cancelled) {
          setDocuments(
            Array.isArray(response?.documents) ? response.documents : [],
          );
        }
      } catch (requestError) {
        if (!cancelled) {
          setDocuments([]);
          setError(requestError.message || "Could not load your documents.");
        }
      } finally {
        if (!cancelled) {
          setDocumentsLoading(false);
        }
      }
    }

    loadDocuments();

    return () => {
      cancelled = true;
    };
  }, [token, refreshKey]);

  const filteredDocuments = useMemo(() => {
    const query = search.trim().toLowerCase();

    if (!query) {
      return documents;
    }

    return documents.filter((document) => {
      const searchableText = [
        document.title,
        document.file_name,
        document.file_type,
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();

      return searchableText.includes(query);
    });
  }, [documents, search]);

if (authLoading) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50">
      <LoadingState label="Loading your workspace..." />
    </div>
  );
}

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-4 sm:px-8">
          <Link to="/dashboard" className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-700 text-sm font-bold text-white shadow-sm">
              SD
            </div>

            <div>
              <p className="text-lg font-bold tracking-tight">SecureDocs AI</p>
              <p className="text-xs text-slate-500">
                Enterprise document workspace
              </p>
            </div>
          </Link>

          <div className="flex items-center gap-3">
            {isAdmin && (
              <Link
                to="/admin"
                className="hidden rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50 sm:inline-flex"
              >
                Admin dashboard
              </Link>
            )}

            <button
              onClick={logout}
              className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white transition hover:bg-slate-700"
            >
              Logout
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-8 px-5 py-8 sm:px-8">
        <section className="overflow-hidden rounded-2xl border border-blue-100 bg-gradient-to-r from-white to-blue-50 p-6 shadow-sm sm:p-8">
          <div className="flex flex-col justify-between gap-6 lg:flex-row lg:items-center">
            <div>
              <p className="text-sm font-semibold text-blue-700">
                EMPLOYEE WORKSPACE
              </p>

              <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
                Welcome, {user?.full_name || user?.name || user?.email}
              </h1>

              <p className="mt-3 max-w-2xl text-sm leading-6 text-slate-600">
                Find the company documents you are authorized to access and get
                answers with the AI assistant.
              </p>

              <div className="mt-5 flex flex-wrap gap-2">
                <span className="rounded-full border border-blue-100 bg-white px-3 py-1.5 text-sm text-slate-700">
                  Department:{" "}
                  <strong className="text-slate-900">{department}</strong>
                </span>

                <span className="rounded-full border border-slate-200 bg-white px-3 py-1.5 text-sm text-slate-700">
                  Role: <strong className="text-slate-900">{roleName}</strong>
                </span>
              </div>
            </div>

            <Link
              to="/chat"
              className="inline-flex shrink-0 items-center justify-center rounded-xl bg-blue-700 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-800"
            >
              Open AI assistant
              <span className="ml-2" aria-hidden="true">
                →
              </span>
            </Link>
          </div>
        </section>

        <section className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <p className="text-sm font-medium text-slate-500">
              Accessible documents
            </p>

            <p className="mt-2 text-3xl font-bold text-slate-900">
              {documentsLoading ? "…" : documents.length}
            </p>

            <p className="mt-2 text-sm text-slate-500">
              Documents available to your account
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <p className="text-sm font-medium text-slate-500">
              Your department
            </p>

            <p className="mt-2 text-3xl font-bold text-slate-900">
              {department}
            </p>

            <p className="mt-2 text-sm text-slate-500">
              Based on your assigned role
            </p>
          </div>
        </section>

        <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <div className="border-b border-slate-200 p-5 sm:p-6">
            <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
              <div>
                <h2 className="text-xl font-bold text-slate-900">
                  Your documents
                </h2>
                <p className="mt-1 text-sm text-slate-500">
                  Search documents you have permission to read.
                </p>
              </div>

              <button
                type="button"
                onClick={() => setRefreshKey((value) => value + 1)}
                className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
              >
                Refresh
              </button>
            </div>

            <div className="mt-5">
              <label
                htmlFor="document-search"
                className="mb-2 block text-sm font-medium text-slate-700"
              >
                Search documents
              </label>

              <input
                id="document-search"
                type="search"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Search by document name or file type..."
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none transition placeholder:text-slate-400 focus:border-blue-500 focus:bg-white focus:ring-4 focus:ring-blue-100"
              />
            </div>
          </div>

          {error && (
            <div className="m-5 space-y-2">
              <Alert type="error">
                <p className="font-semibold">Could not load documents</p>
                <p className="mt-1">{error}</p>
                <p className="mt-2">Click Refresh to try again.</p>
              </Alert>
            </div>
          )}

          {documentsLoading ? (
            <div className="p-10">
              <LoadingState label="Loading your authorized documents..." />
            </div>
          ) : !error && filteredDocuments.length === 0 ? (
            <div className="p-5 sm:p-8">
              <EmptyState
                title={
                  search
                    ? "No matching documents"
                    : "No accessible documents yet"
                }
                description={
                  search
                    ? "Try a different document name or file type."
                    : "When an Admin grants you access to a document, it will appear here."
                }
              />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[680px] text-left">
                <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-6 py-4 font-semibold">Document</th>
                    <th className="px-6 py-4 font-semibold">Type</th>
                    <th className="px-6 py-4 font-semibold">Upload date</th>
                    <th className="px-6 py-4 font-semibold">Status</th>
                    <th className="px-6 py-4 font-semibold">Size</th>
                  </tr>
                </thead>

                <tbody className="divide-y divide-slate-100">
                  {filteredDocuments.map((document) => {
                    const type = getDocumentType(document);
                    const status = document.processing_status || "uploaded";

                    return (
                      <tr
                        key={document.id}
                        className="transition hover:bg-slate-50"
                      >
                        <td className="px-6 py-4">
                          <div className="flex items-center gap-3">
                            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-xs font-bold text-blue-700">
                              {type}
                            </div>

                            <div className="min-w-0">
                              <p className="truncate text-sm font-semibold text-slate-900">
                                {document.title || document.file_name}
                              </p>
                              <p className="mt-1 truncate text-xs text-slate-500">
                                {document.file_name}
                              </p>
                            </div>
                          </div>
                        </td>

                        <td className="px-6 py-4 text-sm text-slate-600">
                          {type}
                        </td>

                        <td className="px-6 py-4 text-sm text-slate-600">
                          {formatDate(document.created_at)}
                        </td>

                        <td className="px-6 py-4">
                          <StatusBadge status={status} />
                        </td>

                        <td className="px-6 py-4 text-sm text-slate-600">
                          {formatFileSize(document.file_size)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {isAdmin && (
          <section className="rounded-2xl border border-blue-100 bg-blue-50 p-5 sm:p-6">
            <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
              <div>
                <h2 className="font-bold text-blue-950">Admin tools</h2>
                <p className="mt-1 text-sm text-blue-800">
                  Manage users, documents, and access permissions.
                </p>
              </div>

              <Link
                to="/admin"
                className="inline-flex justify-center rounded-lg bg-blue-700 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-800"
              >
                Open Admin dashboard
              </Link>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
