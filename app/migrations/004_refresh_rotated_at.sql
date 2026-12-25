-- revoked_at = the token can never be used again (sign-out, theft response).
-- rotated_at = it was traded for a newer token; only these get a short grace window,
-- so two browser tabs refreshing at the same moment don't sign each other out.
ALTER TABLE refresh_tokens ADD COLUMN rotated_at TIMESTAMPTZ;
