const env = process.env;

export const config = {
  port: Number(env.PORT ?? 3000),
  databaseUrl: env.DATABASE_URL ?? "postgres://sample:sample@localhost:5432/sample",
  sessionSecret: env.SESSION_SECRET ?? "sample-dev-secret",
  sessionTtlSeconds: 7 * 24 * 60 * 60,
  bugFlags: (env.SAMPLE_BUGS ?? "").trim(),
};
