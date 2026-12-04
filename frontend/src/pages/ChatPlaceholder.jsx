import { Link } from "react-router-dom";

export default function ChatPlaceholder() {
  return (
    <div className="min-h-screen bg-slate-50 px-5 py-10 text-slate-900">
      <main className="mx-auto max-w-3xl">
        <Link
          to="/dashboard"
          className="text-sm font-semibold text-blue-700 hover:text-blue-800"
        >
          ← Back to dashboard
        </Link>

        <section className="mt-6 rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-blue-50 text-xl">
            ✨
          </div>

          <h1 className="mt-5 text-2xl font-bold">SecureDocs AI Assistant</h1>

          <p className="mt-3 leading-7 text-slate-600">
            Your AI assistant interface will be built on Day 19. It will answer
            questions using only the documents your account is authorized to
            access.
          </p>

          <p className="mt-4 rounded-xl bg-slate-50 p-4 text-sm text-slate-500">
            The secure backend chat endpoint is already available. We’ll connect
            the message input and answer display next.
          </p>
        </section>
      </main>
    </div>
  );
}
