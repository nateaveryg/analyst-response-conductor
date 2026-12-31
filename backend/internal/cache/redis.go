package cache

import (
	"bufio"
	"context"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"math"
	"net"
	"os"
	"strconv"
	"strings"
	"sync"
	"time"
)

const (
	// ModeMemorystore indicates the cache is configured to connect to Memorystore Redis.
	ModeMemorystore = "memorystore"
	// ModeInMemory indicates the cache is running in local thread-safe in-memory mode.
	ModeInMemory = "in-memory"

	defaultOpTimeout       = 2 * time.Second
	defaultStartupTimeout  = 3 * time.Second
	startupHeartbeatKey    = "startup:revision"
	startupHeartbeatTTL    = 24 * time.Hour
	maxBulkStringBytes     = 16 << 20 // 16 MiB safety bound
	defaultMemorySweepHint = 256
)

// ErrStoreClosed is returned when operations are invoked on a closed Store.
var ErrStoreClosed = errors.New("cache store is closed")

// Store defines the cache contract used across backend services and readiness probes.
type Store interface {
	Mode() string
	Ping(ctx context.Context) (time.Duration, error)
	Get(ctx context.Context, key string) (string, bool, error)
	Set(ctx context.Context, key string, value string, ttl time.Duration) error
	Delete(ctx context.Context, key string) error
	Close() error
}

// Config configures Store initialization for either Memorystore Redis or in-memory fallback.
type Config struct {
	Addr        string
	Password    string
	Environment string
	KeyPrefix   string
	Revision    string
	OpTimeout   time.Duration
}

// ResolveKeyPrefix computes the environment-scoped Redis key prefix unless an explicit
// override is supplied via REDIS_KEY_PREFIX.
func ResolveKeyPrefix(environment, override string) string {
	trimmedOverride := strings.TrimSpace(override)
	if trimmedOverride != "" {
		if strings.HasSuffix(trimmedOverride, ":") {
			return trimmedOverride
		}
		return trimmedOverride + ":"
	}

	env := strings.ToLower(strings.TrimSpace(environment))
	switch {
	case env == "development" || env == "dev":
		return "conductor:dev:"
	case env == "staging" || env == "stage":
		return "conductor:staging:"
	case env == "production" || env == "prod" || env == "":
		return "conductor:prod:"
	case strings.HasPrefix(env, "test"):
		return "conductor:test:"
	default:
		clean := strings.Map(func(r rune) rune {
			switch {
			case r >= 'a' && r <= 'z', r >= '0' && r <= '9', r == '-', r == '_':
				return r
			default:
				return '-'
			}
		}, env)
		clean = strings.Trim(clean, "-")
		if clean == "" {
			return "conductor:prod:"
		}
		return "conductor:" + clean + ":"
	}
}

// NewStore initializes a Store from Config. When Addr is unset, it returns a thread-safe
// in-memory TTL store. When Addr is configured, it creates a RESP2 RedisStore, verifies
// connectivity with a bounded startup PING, and writes a revision heartbeat key. Startup
// dial failures degrade gracefully with a warning while keeping Ping() retryable.
func NewStore(ctx context.Context, cfg Config) Store {
	prefix := ResolveKeyPrefix(cfg.Environment, cfg.KeyPrefix)
	addr := strings.TrimSpace(cfg.Addr)
	if addr == "" {
		slog.Info("Memorystore Redis not configured; using in-memory cache",
			"key_prefix", prefix,
		)
		return NewMemoryStore(prefix)
	}

	opTimeout := cfg.OpTimeout
	if opTimeout <= 0 {
		opTimeout = defaultOpTimeout
	}

	store := &RedisStore{
		addr:      addr,
		password:  cfg.Password,
		prefix:    prefix,
		opTimeout: opTimeout,
	}

	if ctx == nil {
		ctx = context.Background()
	}
	startCtx, cancel := context.WithTimeout(ctx, defaultStartupTimeout)
	defer cancel()

	pingDur, err := store.Ping(startCtx)
	if err != nil {
		slog.Warn("Memorystore Redis unreachable at startup; degrading to in-memory fallback",
			"key_prefix", prefix,
			"error", err,
		)
		return store
	}

	pingMS := math.Round(float64(pingDur.Microseconds())/10.0) / 100.0
	slog.Info("Successfully connected and pinged Memorystore Redis",
		"key_prefix", prefix,
		"ping_ms", pingMS,
	)

	rev := strings.TrimSpace(cfg.Revision)
	if rev == "" {
		rev = strings.TrimSpace(os.Getenv("K_REVISION"))
	}
	if rev == "" {
		rev = "local"
	}
	if hbErr := store.Set(startCtx, startupHeartbeatKey, rev, startupHeartbeatTTL); hbErr != nil {
		slog.Warn("Memorystore Redis startup revision heartbeat write failed",
			"key_prefix", prefix,
			"revision", rev,
			"error", hbErr,
		)
	}

	return store
}

// ---------- In-Memory TTL Store ----------

type memoryEntry struct {
	value     string
	expiresAt time.Time
}

// MemoryStore is a thread-safe in-memory Store with TTL expiration used when Redis is not configured.
type MemoryStore struct {
	mu      sync.RWMutex
	prefix  string
	entries map[string]memoryEntry
	closed  bool
}

// NewMemoryStore constructs an in-memory TTL store with the given key prefix.
func NewMemoryStore(prefix string) *MemoryStore {
	return &MemoryStore{
		prefix:  prefix,
		entries: make(map[string]memoryEntry),
	}
}

func (m *MemoryStore) Mode() string {
	return ModeInMemory
}

func (m *MemoryStore) Prefix() string {
	return m.prefix
}

func (m *MemoryStore) Ping(ctx context.Context) (time.Duration, error) {
	if ctx != nil && ctx.Err() != nil {
		return 0, ctx.Err()
	}
	m.mu.RLock()
	closed := m.closed
	m.mu.RUnlock()
	if closed {
		return 0, ErrStoreClosed
	}
	return 0, nil
}

func (m *MemoryStore) Get(ctx context.Context, key string) (string, bool, error) {
	if ctx != nil && ctx.Err() != nil {
		return "", false, ctx.Err()
	}
	fullKey := m.prefix + key
	now := time.Now()

	m.mu.RLock()
	if m.closed {
		m.mu.RUnlock()
		return "", false, ErrStoreClosed
	}
	entry, ok := m.entries[fullKey]
	m.mu.RUnlock()
	if !ok {
		return "", false, nil
	}
	if !entry.expiresAt.IsZero() && now.After(entry.expiresAt) {
		m.mu.Lock()
		if cur, stillExists := m.entries[fullKey]; stillExists && !cur.expiresAt.IsZero() && now.After(cur.expiresAt) {
			delete(m.entries, fullKey)
		}
		m.mu.Unlock()
		return "", false, nil
	}
	return entry.value, true, nil
}

func (m *MemoryStore) Set(ctx context.Context, key string, value string, ttl time.Duration) error {
	if ctx != nil && ctx.Err() != nil {
		return ctx.Err()
	}
	fullKey := m.prefix + key
	ms := clampTTLMillis(ttl)
	now := time.Now()

	m.mu.Lock()
	defer m.mu.Unlock()
	if m.closed {
		return ErrStoreClosed
	}
	if len(m.entries) >= defaultMemorySweepHint {
		for k, e := range m.entries {
			if !e.expiresAt.IsZero() && now.After(e.expiresAt) {
				delete(m.entries, k)
			}
		}
	}
	m.entries[fullKey] = memoryEntry{
		value:     value,
		expiresAt: now.Add(time.Duration(ms) * time.Millisecond),
	}
	return nil
}

func (m *MemoryStore) Delete(ctx context.Context, key string) error {
	if ctx != nil && ctx.Err() != nil {
		return ctx.Err()
	}
	fullKey := m.prefix + key
	m.mu.Lock()
	defer m.mu.Unlock()
	if m.closed {
		return ErrStoreClosed
	}
	delete(m.entries, fullKey)
	return nil
}

func (m *MemoryStore) Close() error {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.closed = true
	m.entries = nil
	return nil
}

// ---------- Zero-Dependency RESP2 Redis Store ----------

// redisServerError wraps an explicit RESP2 `-ERR ...` reply from the Redis server.
// Unlike I/O, timeout, EOF, or RESP framing errors, a valid `-` reply leaves the TCP stream synchronized.
type redisServerError struct {
	msg string
}

func (e *redisServerError) Error() string {
	return "redis error: " + e.msg
}

func isRedisServerError(err error) bool {
	var srvErr *redisServerError
	return errors.As(err, &srvErr)
}

type respReply struct {
	kind  byte
	str   string
	num   int64
	isNil bool
}

// RedisStore is a stdlib-only RESP2 client for Memorystore Redis.
type RedisStore struct {
	lockOnce  sync.Once
	lockCh    chan struct{}
	addr      string
	password  string
	prefix    string
	opTimeout time.Duration
	conn      net.Conn
	reader    *bufio.Reader
	closed    bool
}

func (r *RedisStore) initLock() chan struct{} {
	r.lockOnce.Do(func() {
		r.lockCh = make(chan struct{}, 1)
	})
	return r.lockCh
}

func (r *RedisStore) acquireLock(ctx context.Context) error {
	if ctx == nil {
		ctx = context.Background()
	}
	if err := ctx.Err(); err != nil {
		return err
	}
	ch := r.initLock()
	select {
	case ch <- struct{}{}:
		if err := ctx.Err(); err != nil {
			<-ch
			return err
		}
		return nil
	case <-ctx.Done():
		return ctx.Err()
	}
}

func (r *RedisStore) releaseLock() {
	<-r.initLock()
}

func (r *RedisStore) Mode() string {
	return ModeMemorystore
}

func (r *RedisStore) Prefix() string {
	return r.prefix
}

func (r *RedisStore) Ping(ctx context.Context) (time.Duration, error) {
	if ctx == nil {
		ctx = context.Background()
	}
	start := time.Now()
	validate := func(reply respReply) error {
		if (reply.kind == '+' || reply.kind == '$') && strings.EqualFold(reply.str, "PONG") {
			return nil
		}
		return fmt.Errorf("unexpected redis PING reply: kind=%q value=%q", reply.kind, reply.str)
	}
	if _, err := r.doCommand(ctx, validate, "PING"); err != nil {
		return 0, err
	}
	return time.Since(start), nil
}

func (r *RedisStore) Get(ctx context.Context, key string) (string, bool, error) {
	if ctx == nil {
		ctx = context.Background()
	}
	validate := func(reply respReply) error {
		if reply.kind == '$' {
			return nil
		}
		return fmt.Errorf("unexpected redis GET reply kind %q", reply.kind)
	}
	reply, err := r.doCommand(ctx, validate, "GET", r.prefix+key)
	if err != nil {
		return "", false, err
	}
	if reply.isNil {
		return "", false, nil
	}
	return reply.str, true, nil
}

func (r *RedisStore) Set(ctx context.Context, key string, value string, ttl time.Duration) error {
	if ctx == nil {
		ctx = context.Background()
	}
	ms := clampTTLMillis(ttl)
	validate := func(reply respReply) error {
		if reply.kind == '+' && strings.EqualFold(reply.str, "OK") {
			return nil
		}
		return fmt.Errorf("unexpected redis SET reply: kind=%q value=%q", reply.kind, reply.str)
	}
	_, err := r.doCommand(ctx, validate, "SET", r.prefix+key, value, "PX", strconv.FormatInt(ms, 10))
	return err
}

func (r *RedisStore) Delete(ctx context.Context, key string) error {
	if ctx == nil {
		ctx = context.Background()
	}
	validate := func(reply respReply) error {
		if reply.kind == ':' {
			return nil
		}
		return fmt.Errorf("unexpected redis DEL reply kind %q", reply.kind)
	}
	_, err := r.doCommand(ctx, validate, "DEL", r.prefix+key)
	return err
}

func (r *RedisStore) Close() error {
	_ = r.acquireLock(context.Background())
	defer r.releaseLock()
	r.closed = true
	return r.resetConnLocked()
}

func (r *RedisStore) doCommand(ctx context.Context, validate func(respReply) error, args ...string) (respReply, error) {
	if err := r.acquireLock(ctx); err != nil {
		return respReply{}, err
	}
	defer r.releaseLock()

	if r.closed {
		return respReply{}, ErrStoreClosed
	}

	reused := r.conn != nil
	if !reused {
		if err := r.dialAndAuthLocked(ctx); err != nil {
			return respReply{}, err
		}
	}

	reply, err := r.execOnceLocked(ctx, args...)
	if err == nil {
		if validate != nil {
			if vErr := validate(reply); vErr != nil {
				_ = r.resetConnLocked()
				return respReply{}, vErr
			}
		}
		return reply, nil
	}
	if isRedisServerError(err) {
		return respReply{}, err
	}

	// Any I/O, timeout, EOF, or RESP parse error immediately closes and nils the socket
	// so protocol desynchronization can never poison subsequent commands.
	_ = r.resetConnLocked()

	// Perform a single clean reconnect retry when a previously cached connection broke
	// and the caller's context has not yet expired or been cancelled.
	if reused && ctx.Err() == nil && !r.closed {
		if dialErr := r.dialAndAuthLocked(ctx); dialErr != nil {
			return respReply{}, dialErr
		}
		retryReply, retryErr := r.execOnceLocked(ctx, args...)
		if retryErr == nil {
			if validate != nil {
				if vErr := validate(retryReply); vErr != nil {
					_ = r.resetConnLocked()
					return respReply{}, vErr
				}
			}
			return retryReply, nil
		}
		if !isRedisServerError(retryErr) {
			_ = r.resetConnLocked()
		}
		return respReply{}, retryErr
	}

	return respReply{}, err
}

func (r *RedisStore) dialAndAuthLocked(ctx context.Context) error {
	deadline := r.effectiveDeadline(ctx)
	dialCtx, cancel := context.WithDeadline(ctx, deadline)
	defer cancel()

	var dialer net.Dialer
	conn, err := dialer.DialContext(dialCtx, "tcp", r.addr)
	if err != nil {
		return fmt.Errorf("redis dial failed: %w", err)
	}

	r.conn = conn
	r.reader = bufio.NewReaderSize(conn, 4096)

	if r.password != "" {
		authReply, authErr := r.execOnceLocked(ctx, "AUTH", r.password)
		if authErr != nil {
			_ = r.resetConnLocked()
			return fmt.Errorf("redis AUTH failed: %w", authErr)
		}
		if authReply.kind != '+' || !strings.EqualFold(authReply.str, "OK") {
			_ = r.resetConnLocked()
			return fmt.Errorf("redis AUTH returned unexpected reply kind %q", authReply.kind)
		}
	}
	return nil
}

func (r *RedisStore) execOnceLocked(ctx context.Context, args ...string) (respReply, error) {
	if r.conn == nil || r.reader == nil {
		return respReply{}, errors.New("redis connection not initialized")
	}

	conn := r.conn
	deadline := r.effectiveDeadline(ctx)
	if err := conn.SetDeadline(deadline); err != nil {
		return respReply{}, fmt.Errorf("redis set deadline failed: %w", err)
	}

	// Interrupt blocked socket I/O immediately if ctx is cancelled before deadline,
	// and synchronize callback completion before returning so no stale goroutine can
	// overwrite the deadline of a reused connection on a subsequent command.
	if ctx != nil && ctx.Done() != nil {
		cancelDone := make(chan struct{})
		stopCancel := context.AfterFunc(ctx, func() {
			defer close(cancelDone)
			_ = conn.SetDeadline(time.Now())
		})
		defer func() {
			if !stopCancel() {
				<-cancelDone
			}
		}()
	}

	if err := writeRESPCommand(conn, args...); err != nil {
		return respReply{}, fmt.Errorf("redis write failed: %w", err)
	}

	reply, err := readRESPReply(r.reader)
	if err != nil {
		return respReply{}, err
	}
	if reply.kind == '-' {
		return respReply{}, &redisServerError{msg: reply.str}
	}
	return reply, nil
}

func (r *RedisStore) resetConnLocked() error {
	var closeErr error
	if r.conn != nil {
		closeErr = r.conn.Close()
	}
	r.conn = nil
	r.reader = nil
	return closeErr
}

func (r *RedisStore) effectiveDeadline(ctx context.Context) time.Time {
	timeout := r.opTimeout
	if timeout <= 0 {
		timeout = defaultOpTimeout
	}
	d := time.Now().Add(timeout)
	if ctx != nil {
		if ctxDeadline, ok := ctx.Deadline(); ok && ctxDeadline.Before(d) {
			return ctxDeadline
		}
	}
	return d
}

func clampTTLMillis(ttl time.Duration) int64 {
	ms := ttl.Milliseconds()
	if ms < 1 {
		return 1
	}
	return ms
}

func writeRESPCommand(w io.Writer, args ...string) error {
	var b strings.Builder
	b.Grow(64)
	b.WriteByte('*')
	b.WriteString(strconv.Itoa(len(args)))
	b.WriteString("\r\n")
	for _, arg := range args {
		b.WriteByte('$')
		b.WriteString(strconv.Itoa(len(arg)))
		b.WriteString("\r\n")
		b.WriteString(arg)
		b.WriteString("\r\n")
	}
	_, err := io.WriteString(w, b.String())
	return err
}

func readRESPReply(r *bufio.Reader) (respReply, error) {
	line, err := readRESPLine(r)
	if err != nil {
		return respReply{}, err
	}
	if len(line) == 0 {
		return respReply{}, errors.New("redis RESP parse error: empty response line")
	}

	prefix := line[0]
	payload := line[1:]

	switch prefix {
	case '+', '-':
		return respReply{kind: prefix, str: payload}, nil
	case ':':
		n, parseErr := strconv.ParseInt(payload, 10, 64)
		if parseErr != nil {
			return respReply{}, fmt.Errorf("redis RESP parse error: invalid integer %q: %w", payload, parseErr)
		}
		return respReply{kind: ':', num: n}, nil
	case '$':
		n, parseErr := strconv.Atoi(payload)
		if parseErr != nil || n < -1 || n > maxBulkStringBytes {
			return respReply{}, fmt.Errorf("redis RESP parse error: invalid bulk string length %q", payload)
		}
		if n == -1 {
			return respReply{kind: '$', isNil: true}, nil
		}
		buf := make([]byte, n+2)
		if _, readErr := io.ReadFull(r, buf); readErr != nil {
			return respReply{}, fmt.Errorf("redis RESP bulk read failed: %w", readErr)
		}
		if buf[n] != '\r' || buf[n+1] != '\n' {
			return respReply{}, errors.New("redis RESP parse error: missing CRLF terminator after bulk string")
		}
		return respReply{kind: '$', str: string(buf[:n])}, nil
	default:
		return respReply{}, fmt.Errorf("redis RESP parse error: unsupported reply prefix %q", prefix)
	}
}

func readRESPLine(r *bufio.Reader) (string, error) {
	line, err := r.ReadString('\n')
	if err != nil {
		return "", fmt.Errorf("redis RESP read line failed: %w", err)
	}
	if len(line) < 2 || line[len(line)-2] != '\r' {
		return "", errors.New("redis RESP parse error: line not terminated by CRLF")
	}
	return line[:len(line)-2], nil
}
