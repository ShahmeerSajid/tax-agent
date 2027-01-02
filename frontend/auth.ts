/**
 * Google sign-in for Ratios, with Auth.js (the next-auth package).
 *
 * Google checks the person's password; we never see or store it. After they
 * sign in, Auth.js keeps who they are (name, email and Google's permanent id
 * for them, called "sub") in a locked, signed cookie. AUTH_SECRET in
 * .env.local is the key that locks it. No database is needed here: our own
 * users table is filled by FastAPI when a signed-in person first chats.
 *
 * The Google provider reads AUTH_GOOGLE_ID and AUTH_GOOGLE_SECRET from
 * .env.local by itself, so no keys appear in this code.
 *
 * Our own branded page at /signin is used instead of Auth.js's plain one,
 * both for signing in and for showing sign-in problems (such as a Google
 * account that is not on the test users list yet).
 *
 * Other files import from here:
 *   handlers  – the /api/auth/... pages Google sends people back to
 *   auth()    – "who is signed in?" on the server
 *   signIn / signOut – used by the sign-in and sign-out buttons
 */

import NextAuth from "next-auth";
import Google from "next-auth/providers/google";

export const { handlers, auth, signIn, signOut } = NextAuth({
  providers: [Google],
  session: { strategy: "jwt" },
  pages: { signIn: "/signin", error: "/signin" },
  callbacks: {
    // Runs whenever the sign-in cookie is created or read. Right after a
    // Google sign-in, `account` is filled in: we copy Google's permanent id
    // for this person into the cookie, because emails can change but this id
    // never does. It is what FastAPI uses to find their saved chats.
    jwt({ token, account }) {
      if (account?.provider === "google") {
        token.googleSub = account.providerAccountId;
      }
      return token;
    },

    // Builds the session object the app reads with auth(): name and email
    // come by default, and we add the Google id next to them.
    session({ session, token }) {
      if (token.googleSub) {
        session.googleSub = token.googleSub;
      }
      return session;
    },
  },
});
