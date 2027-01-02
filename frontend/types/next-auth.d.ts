/**
 * Tells TypeScript about the one extra field we add in auth.ts: googleSub,
 * Google's permanent id for the signed-in person. Without this file,
 * TypeScript would complain that session.googleSub and token.googleSub do
 * not exist. It contains no code that runs; it only describes types.
 */

import "next-auth";
import "next-auth/jwt";

declare module "next-auth" {
  interface Session {
    googleSub?: string;
  }
}

declare module "next-auth/jwt" {
  interface JWT {
    googleSub?: string;
  }
}
