INSERT INTO users (email, password_hash, role)
VALUES (
    'admin@example.com',
    '$argon2id$v=19$m=65536,t=3,p=4$9JSuHatYKaeFmu4oEaHMjw$vFGUXoqHMACeNrtXFX1hl3CC0iEYt9qeUWUBAVDQi/M',
    'admin'
)
ON CONFLICT (email) DO UPDATE
SET password_hash = EXCLUDED.password_hash,
    role = EXCLUDED.role,
    updated_at = CURRENT_TIMESTAMP;
