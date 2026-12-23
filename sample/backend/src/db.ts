import pg from "pg";
import { config } from "./config.ts";

// Giữ nguyên cột DATE dạng 'YYYY-MM-DD' thay vì để pg chuyển sang Date theo múi giờ máy.
pg.types.setTypeParser(1082, (value) => value);

export const pool = new pg.Pool({ connectionString: config.databaseUrl });
