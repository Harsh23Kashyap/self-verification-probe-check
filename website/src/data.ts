// Loads public/data.json, which build/project_data.py writes from validated results only.
export interface Chunk { i: number; end_token: number; label: boolean; source: string; probe: number; answer: string }
export interface Trace {
  id: number; question: string; reference: string; question_only: number; mixed: boolean; pairs: number;
  within_probe: number | null; within_position: number | null; chunks: Chunk[];
}
export interface StudyData {
  schema: number;
  package_version: string;
  data_sha256: string;
  claims: { id: string; text: string; display_values: string[] }[];
  redaction: { email: number; phone: number; name: number };
  sources: { traces: string; labels: string; analysis: string; questions: string };
  traces: Trace[];
}

export async function loadData(): Promise<StudyData> {
  const res = await fetch(new URL("data.json", document.baseURI), { cache: "no-store" });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const data = (await res.json()) as StudyData;
  if (data.schema !== 1 || !Array.isArray(data.claims) || !Array.isArray(data.traces) || !data.traces.length) throw new Error("unexpected data shape");
  return data;
}
