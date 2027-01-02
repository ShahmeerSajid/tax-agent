"use server";

/**
 * Server actions: small functions that run on the server when a button is
 * clicked in the browser. The sign-in and sign-out buttons use these, so
 * nothing secret ever runs in the browser.
 */

import { signIn, signOut } from "@/auth";

// Sends the visitor to Google to sign in, then back to the page they were on.
export async function signInWithGoogle() {
  await signIn("google");
}

// Signs the visitor out and brings them back to the landing page.
export async function signOutUser() {
  await signOut({ redirectTo: "/" });
}
