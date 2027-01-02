/**
 * The sign-in pages Auth.js needs, under /api/auth/... For example,
 * /api/auth/callback/google is where Google sends people back after they sign
 * in (the redirect address we registered in Google Cloud). The folder name
 * [...nextauth] means "every address under /api/auth/" comes to this file.
 * All the logic lives in auth.ts; this file only connects it to those URLs.
 */

import { handlers } from "@/auth";

export const { GET, POST } = handlers;
