import fs from "fs";
import path from "path";
const moduleDir = path.dirname(new URL(import.meta.url).pathname);
const appRoot = process.env.APP_ROOT || path.resolve(moduleDir, "..");

export const learningDataDir = process.env.LEARNING_DATA_DIR || path.join(appRoot, "data/learning");
const profilePath = path.join(learningDataDir, "profile.json");

function ensureDir(dir: string) {
  fs.mkdirSync(dir, { recursive: true });
}

export function initializeLearningStore() {
  ensureDir(learningDataDir);
  ensureDir(path.join(learningDataDir, "plans"));
  ensureDir(path.join(learningDataDir, "records"));
  ensureDir(path.join(learningDataDir, "reports"));
}

export function getProfile() {
  if (!fs.existsSync(profilePath)) return null;
  return JSON.parse(fs.readFileSync(profilePath, "utf-8"));
}

export function saveProfile(profile: Record<string, unknown>) {
  const previous = getProfile() || {};
  const next = {
    ...previous,
    ...profile,
    updated_at: new Date().toISOString(),
  };
  fs.writeFileSync(profilePath, `${JSON.stringify(next, null, 2)}\n`, "utf-8");
  return next;
}

export type LearningArtifactType = "plan" | "record" | "report";

export function saveLearningArtifact(type: LearningArtifactType, content: unknown) {
  const day = new Date().toISOString().slice(0, 10);
  const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
  const targetDir = type === "record"
    ? path.join(learningDataDir, "records", day)
    : path.join(learningDataDir, type === "plan" ? "plans" : "reports");
  ensureDir(targetDir);

  const extension = type === "record" ? "json" : "md";
  const filePath = path.join(targetDir, `${type}-${day}-${id}.${extension}`);
  const body = type === "record"
    ? `${JSON.stringify({ saved_at: new Date().toISOString(), content }, null, 2)}\n`
    : typeof content === "string" ? content : JSON.stringify(content, null, 2);
  fs.writeFileSync(filePath, body, "utf-8");
  return { filePath, savedAt: new Date().toISOString() };
}

export function getLearningStoreSummary() {
  const countFiles = (dir: string) => fs.existsSync(dir)
    ? fs.readdirSync(dir, { recursive: true }).filter((entry) => typeof entry === "string" && !entry.startsWith(".")).length
    : 0;

  return {
    dataDir: learningDataDir,
    profile: getProfile(),
    plans: countFiles(path.join(learningDataDir, "plans")),
    records: countFiles(path.join(learningDataDir, "records")),
    reports: countFiles(path.join(learningDataDir, "reports")),
  };
}
