package cache

import (
	"bufio"
	"context"
	"errors"
	"fmt"
	"io"
	"net"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

type recordedCommand struct {
	args []string
}

type mockRESPServer struct {
	ln               net.Listener
	mu               sync.Mutex
	kv               map[string]string
	ttls             map[string]int64
	commands         []recordedCommand
	password         string
	dropNextConn     atomic.Bool
	corruptNext      atomic.Bool
	wrongTypeNext    atomic.Bool
	stallNext        atomic.Int64 // milliseconds
	stallStartedCh   chan struct{}
	connCount        atomic.Int64
	wg               sync.WaitGroup
	closed           atomic.Bool
}

func newMockRESPServerOnAddr(t *testing.T, addr string, password string) *mockRESPServer {
	t.Helper()
	ln, err := net.Listen("tcp", addr)
	if err != nil {
		t.Fatalf("failed to start mock RESP server on %s: %v", addr, err)
	}
	s := &mockRESPServer{
		ln:             ln,
		kv:             make(map[string]string),
		ttls:           make(map[string]int64),
		password:       password,
		stallStartedCh: make(chan struct{}, 8),
	}
	s.wg.Add(1)
	go s.acceptLoop()
	t.Cleanup(func() {
		s.Close()
	})
	return s
}

func newMockRESPServer(t *testing.T, password string) *mockRESPServer {
	t.Helper()
	return newMockRESPServerOnAddr(t, "127.0.0.1:0", password)
}

func (s *mockRESPServer) Addr() string {
	return s.ln.Addr().String()
}

func (s *mockRESPServer) Close() {
	if s.closed.Swap(true) {
		return
	}
	_ = s.ln.Close()
	s.wg.Wait()
}

func (s *mockRESPServer) Commands() []recordedCommand {
	s.mu.Lock()
	defer s.mu.Unlock()
	out := make([]recordedCommand, len(s.commands))
	copy(out, s.commands)
	return out
}

func (s *mockRESPServer) GetRaw(key string) (string, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	v, ok := s.kv[key]
	return v, ok
}

func (s *mockRESPServer) GetPX(key string) (int64, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	v, ok := s.ttls[key]
	return v, ok
}

func (s *mockRESPServer) acceptLoop() {
	defer s.wg.Done()
	for {
		conn, err := s.ln.Accept()
		if err != nil {
			return
		}
		s.connCount.Add(1)
		s.wg.Add(1)
		go s.handleConn(conn)
	}
}

func (s *mockRESPServer) handleConn(conn net.Conn) {
	defer s.wg.Done()
	defer conn.Close()

	reader := bufio.NewReader(conn)
	authed := s.password == ""

	for {
		args, err := readRESPArray(reader)
		if err != nil {
			return
		}
		if len(args) == 0 {
			return
		}

		if s.dropNextConn.Swap(false) {
			return
		}
		if s.corruptNext.Swap(false) {
			_, _ = io.WriteString(conn, "!!!GARBAGE_NOT_RESP\n")
			return
		}
		if s.wrongTypeNext.Swap(false) {
			_, _ = io.WriteString(conn, ":999\r\n")
			continue
		}
		if stallMS := s.stallNext.Swap(0); stallMS > 0 {
			select {
			case s.stallStartedCh <- struct{}{}:
			default:
			}
			time.Sleep(time.Duration(stallMS) * time.Millisecond)
		}

		s.mu.Lock()
		cp := make([]string, len(args))
		copy(cp, args)
		s.commands = append(s.commands, recordedCommand{args: cp})
		s.mu.Unlock()

		cmd := strings.ToUpper(args[0])
		if cmd == "AUTH" {
			if len(args) != 2 || args[1] != s.password {
				_, _ = io.WriteString(conn, "-WRONGPASS invalid username-password pair\r\n")
				continue
			}
			authed = true
			_, _ = io.WriteString(conn, "+OK\r\n")
			continue
		}

		if !authed {
			_, _ = io.WriteString(conn, "-NOAUTH Authentication required.\r\n")
			continue
		}

		switch cmd {
		case "PING":
			_, _ = io.WriteString(conn, "+PONG\r\n")
		case "GET":
			if len(args) != 2 {
				_, _ = io.WriteString(conn, "-ERR wrong number of arguments for 'get'\r\n")
				continue
			}
			if strings.HasSuffix(args[1], "__trigger_err__") {
				_, _ = io.WriteString(conn, "-WRONGTYPE Operation against a key holding the wrong kind of value\r\n")
				continue
			}
			s.mu.Lock()
			val, ok := s.kv[args[1]]
			s.mu.Unlock()
			if !ok {
				_, _ = io.WriteString(conn, "$-1\r\n")
			} else {
				_, _ = fmt.Fprintf(conn, "$%d\r\n%s\r\n", len(val), val)
			}
		case "SET":
			if len(args) < 3 {
				_, _ = io.WriteString(conn, "-ERR wrong number of arguments for 'set'\r\n")
				continue
			}
			var px int64
			if len(args) == 5 && strings.EqualFold(args[3], "PX") {
				parsed, pErr := strconv.ParseInt(args[4], 10, 64)
				if pErr != nil || parsed <= 0 {
					_, _ = io.WriteString(conn, "-ERR invalid expire time in 'set' command\r\n")
					continue
				}
				px = parsed
			}
			s.mu.Lock()
			s.kv[args[1]] = args[2]
			s.ttls[args[1]] = px
			s.mu.Unlock()
			_, _ = io.WriteString(conn, "+OK\r\n")
		case "DEL":
			if len(args) != 2 {
				_, _ = io.WriteString(conn, "-ERR wrong number of arguments for 'del'\r\n")
				continue
			}
			s.mu.Lock()
			_, existed := s.kv[args[1]]
			delete(s.kv, args[1])
			delete(s.ttls, args[1])
			s.mu.Unlock()
			if existed {
				_, _ = io.WriteString(conn, ":1\r\n")
			} else {
				_, _ = io.WriteString(conn, ":0\r\n")
			}
		default:
			_, _ = fmt.Fprintf(conn, "-ERR unknown command '%s'\r\n", cmd)
		}
	}
}

func readRESPArray(r *bufio.Reader) ([]string, error) {
	header, err := readRESPLine(r)
	if err != nil {
		return nil, err
	}
	if len(header) < 2 || header[0] != '*' {
		return nil, fmt.Errorf("expected array header, got %q", header)
	}
	count, err := strconv.Atoi(header[1:])
	if err != nil || count < 0 {
		return nil, fmt.Errorf("invalid array count %q", header)
	}
	args := make([]string, 0, count)
	for i := 0; i < count; i++ {
		lenLine, err := readRESPLine(r)
		if err != nil {
			return nil, err
		}
		if len(lenLine) < 2 || lenLine[0] != '$' {
			return nil, fmt.Errorf("expected bulk length, got %q", lenLine)
		}
		n, err := strconv.Atoi(lenLine[1:])
		if err != nil || n < 0 {
			return nil, fmt.Errorf("invalid bulk length %q", lenLine)
		}
		buf := make([]byte, n+2)
		if _, err := io.ReadFull(r, buf); err != nil {
			return nil, err
		}
		args = append(args, string(buf[:n]))
	}
	return args, nil
}

func TestResolveKeyPrefix(t *testing.T) {
	tests := []struct {
		env      string
		override string
		want     string
	}{
		{"development", "", "conductor:dev:"},
		{"dev", "", "conductor:dev:"},
		{"staging", "", "conductor:staging:"},
		{"production", "", "conductor:prod:"},
		{"prod", "", "conductor:prod:"},
		{"", "", "conductor:prod:"},
		{"test", "", "conductor:test:"},
		{"test-e2e", "", "conductor:test:"},
		{"production", "custom:ns:", "custom:ns:"},
		{"production", "  custom-prefix  ", "custom-prefix:"},
	}
	for _, tc := range tests {
		got := ResolveKeyPrefix(tc.env, tc.override)
		if got != tc.want {
			t.Errorf("ResolveKeyPrefix(%q, %q) = %q, want %q", tc.env, tc.override, got, tc.want)
		}
	}
}

func TestMemoryStore_BasicTTLAndConcurrency(t *testing.T) {
	ctx := context.Background()
	store := NewStore(ctx, Config{
		Addr:        "",
		Environment: "test",
	})
	defer store.Close()

	if store.Mode() != ModeInMemory {
		t.Fatalf("expected ModeInMemory, got %q", store.Mode())
	}
	if _, err := store.Ping(ctx); err != nil {
		t.Fatalf("expected Ping nil error, got %v", err)
	}

	if err := store.Set(ctx, "k1", "v1", 50*time.Millisecond); err != nil {
		t.Fatalf("Set failed: %v", err)
	}
	val, hit, err := store.Get(ctx, "k1")
	if err != nil || !hit || val != "v1" {
		t.Fatalf("expected hit 'v1', got val=%q hit=%v err=%v", val, hit, err)
	}

	time.Sleep(70 * time.Millisecond)
	_, hit, err = store.Get(ctx, "k1")
	if err != nil || hit {
		t.Fatalf("expected expired miss, got hit=%v err=%v", hit, err)
	}

	// Sub-millisecond TTL clamps safely to >= 1ms.
	if err := store.Set(ctx, "k-sub", "v-sub", 500*time.Microsecond); err != nil {
		t.Fatalf("sub-ms Set failed: %v", err)
	}
	if err := store.Delete(ctx, "k-sub"); err != nil {
		t.Fatalf("Delete failed: %v", err)
	}

	// Concurrent operations under -race asserting zero errors.
	var wg sync.WaitGroup
	errCh := make(chan error, 64)
	for i := 0; i < 16; i++ {
		wg.Add(1)
		go func(id int) {
			defer wg.Done()
			key := fmt.Sprintf("worker:%d", id)
			for j := 0; j < 20; j++ {
				want := fmt.Sprintf("val-%d-%d", id, j)
				if err := store.Set(ctx, key, want, time.Second); err != nil {
					errCh <- err
					return
				}
				got, hit, err := store.Get(ctx, key)
				if err != nil || !hit || got != want {
					errCh <- fmt.Errorf("memory store mismatch for %s: hit=%v got=%q want=%q err=%v", key, hit, got, want, err)
					return
				}
			}
			if err := store.Delete(ctx, key); err != nil {
				errCh <- err
			}
		}(i)
	}
	wg.Wait()
	close(errCh)
	for err := range errCh {
		t.Errorf("concurrent MemoryStore error: %v", err)
	}

	if err := store.Close(); err != nil {
		t.Fatalf("Close failed: %v", err)
	}
	if _, err := store.Ping(ctx); !errors.Is(err, ErrStoreClosed) {
		t.Errorf("expected ErrStoreClosed after Close, got %v", err)
	}
}

func TestRedisStore_EndToEndCommandsAndHeartbeat(t *testing.T) {
	srv := newMockRESPServer(t, "")
	ctx := context.Background()

	t.Setenv("K_REVISION", "")
	store := NewStore(ctx, Config{
		Addr:        srv.Addr(),
		Environment: "staging",
	})
	defer store.Close()

	if store.Mode() != ModeMemorystore {
		t.Fatalf("expected ModeMemorystore, got %q", store.Mode())
	}

	// Startup heartbeat defaults to "local" under environment prefix when K_REVISION is empty.
	hbVal, ok := srv.GetRaw("conductor:staging:startup:revision")
	if !ok || hbVal != "local" {
		t.Fatalf("expected startup heartbeat 'local', got ok=%v val=%q", ok, hbVal)
	}
	hbPX, _ := srv.GetPX("conductor:staging:startup:revision")
	if hbPX != 86400000 {
		t.Errorf("expected startup heartbeat PX 86400000, got %d", hbPX)
	}

	// Ping returns duration.
	dur, err := store.Ping(ctx)
	if err != nil {
		t.Fatalf("Ping failed: %v", err)
	}
	if dur < 0 {
		t.Errorf("expected non-negative ping duration, got %v", dur)
	}

	// Miss returns ("", false, nil).
	val, hit, err := store.Get(ctx, "missing-key")
	if err != nil || hit || val != "" {
		t.Fatalf("expected miss, got val=%q hit=%v err=%v", val, hit, err)
	}

	// Binary-safe round-trip: raw CRLF bytes (0x0d 0x0a), UTF-8 multibyte, empty bulk string, and > 8 KiB bulk payload.
	rawCRLF := "line1\r\nline2\r\n\r\n{\"emoji\":\"🚀\",\"dash\":\"—\"}\r\nend"
	if err := store.Set(ctx, "workspaces:list", rawCRLF, 250*time.Millisecond); err != nil {
		t.Fatalf("Set raw CRLF failed: %v", err)
	}
	gotVal, hit, err := store.Get(ctx, "workspaces:list")
	if err != nil || !hit || gotVal != rawCRLF {
		t.Fatalf("expected raw CRLF round-trip, got hit=%v err=%v val=%q", hit, err, gotVal)
	}
	if px, _ := srv.GetPX("conductor:staging:workspaces:list"); px != 250 {
		t.Errorf("expected PX=250 for 250ms TTL, got %d", px)
	}

	// Empty bulk string ($0\r\n\r\n) is a hit with empty string, distinct from nil miss ($-1\r\n).
	if err := store.Set(ctx, "empty-val", "", time.Second); err != nil {
		t.Fatalf("Set empty-val failed: %v", err)
	}
	gotEmpty, hit, err := store.Get(ctx, "empty-val")
	if err != nil || !hit || gotEmpty != "" {
		t.Fatalf("expected empty string hit, got val=%q hit=%v err=%v", gotEmpty, hit, err)
	}

	// Large > 8 KiB bulk payload spanning multiple bufio.Reader (4096-byte) buffer reads with embedded CRLFs.
	largePayload := strings.Repeat("chunk-0123456789\r\n", 600) // ~10.8 KiB
	if len(largePayload) <= 8192 {
		t.Fatalf("test setup bug: expected > 8 KiB payload, got %d", len(largePayload))
	}
	if err := store.Set(ctx, "large-blob", largePayload, time.Minute); err != nil {
		t.Fatalf("Set large-blob failed: %v", err)
	}
	gotLarge, hit, err := store.Get(ctx, "large-blob")
	if err != nil || !hit || gotLarge != largePayload {
		t.Fatalf("expected >8KiB payload exact match, hit=%v err=%v len=%d wantLen=%d", hit, err, len(gotLarge), len(largePayload))
	}

	// Sub-millisecond and zero TTLs clamp to PX 1 (never EX 0).
	if err := store.Set(ctx, "tiny-ttl", "x", 500*time.Microsecond); err != nil {
		t.Fatalf("Set tiny-ttl failed: %v", err)
	}
	if px, _ := srv.GetPX("conductor:staging:tiny-ttl"); px != 1 {
		t.Errorf("expected clamped PX=1 for 500us TTL, got %d", px)
	}
	if err := store.Set(ctx, "zero-ttl", "y", 0); err != nil {
		t.Fatalf("Set zero-ttl failed: %v", err)
	}
	if px, _ := srv.GetPX("conductor:staging:zero-ttl"); px != 1 {
		t.Errorf("expected clamped PX=1 for 0 TTL, got %d", px)
	}

	// Delete removes key.
	if err := store.Delete(ctx, "workspaces:list"); err != nil {
		t.Fatalf("Delete failed: %v", err)
	}
	_, hit, err = store.Get(ctx, "workspaces:list")
	if err != nil || hit {
		t.Fatalf("expected miss after Delete, got hit=%v err=%v", hit, err)
	}
}

func TestRedisStore_ServerErrorPreservesSocketAndCloseEnforcesClosedState(t *testing.T) {
	srv := newMockRESPServer(t, "")
	ctx := context.Background()

	store := NewStore(ctx, Config{
		Addr:        srv.Addr(),
		Environment: "test",
	})
	defer store.Close()

	if err := store.Set(ctx, "healthy-key", "still-synced", time.Minute); err != nil {
		t.Fatalf("initial Set failed: %v", err)
	}
	connsBefore := srv.connCount.Load()

	// Valid RESP -WRONGTYPE server error leaves the TCP stream open and synchronized.
	_, _, err := store.Get(ctx, "__trigger_err__")
	if err == nil || !strings.Contains(err.Error(), "WRONGTYPE") {
		t.Fatalf("expected WRONGTYPE server error, got %v", err)
	}
	if srv.connCount.Load() != connsBefore {
		t.Errorf("expected TCP connection preserved after valid -ERR reply, conns before=%d after=%d", connsBefore, srv.connCount.Load())
	}
	val, hit, err := store.Get(ctx, "healthy-key")
	if err != nil || !hit || val != "still-synced" {
		t.Fatalf("expected next command synchronized on same socket, got val=%q hit=%v err=%v", val, hit, err)
	}
	if srv.connCount.Load() != connsBefore {
		t.Errorf("expected same socket reused after -ERR, conns before=%d after=%d", connsBefore, srv.connCount.Load())
	}

	// Unexpected reply kind resets the socket under lock and next command dials cleanly.
	srv.wrongTypeNext.Store(true)
	if _, _, err := store.Get(ctx, "healthy-key"); err == nil {
		t.Fatalf("expected error on unexpected RESP integer reply for GET")
	}
	rs := store.(*RedisStore)
	_ = rs.acquireLock(ctx)
	connNil := rs.conn == nil
	rs.releaseLock()
	if !connNil {
		t.Fatalf("expected unexpected reply kind to close and nil socket under lock")
	}
	val, hit, err = store.Get(ctx, "healthy-key")
	if err != nil || !hit || val != "still-synced" {
		t.Fatalf("expected clean reconnect after unexpected reply kind, got val=%q hit=%v err=%v", val, hit, err)
	}

	// Close() returns ErrStoreClosed on all subsequent operations.
	if err := store.Close(); err != nil {
		t.Fatalf("Close failed: %v", err)
	}
	if _, err := store.Ping(ctx); !errors.Is(err, ErrStoreClosed) {
		t.Errorf("Ping after Close: expected ErrStoreClosed, got %v", err)
	}
	if _, _, err := store.Get(ctx, "healthy-key"); !errors.Is(err, ErrStoreClosed) {
		t.Errorf("Get after Close: expected ErrStoreClosed, got %v", err)
	}
	if err := store.Set(ctx, "k", "v", time.Second); !errors.Is(err, ErrStoreClosed) {
		t.Errorf("Set after Close: expected ErrStoreClosed, got %v", err)
	}
	if err := store.Delete(ctx, "k"); !errors.Is(err, ErrStoreClosed) {
		t.Errorf("Delete after Close: expected ErrStoreClosed, got %v", err)
	}
}

func TestRedisStore_RevisionFromEnv(t *testing.T) {
	srv := newMockRESPServer(t, "")
	t.Setenv("K_REVISION", "conductor-v3-backend-prod-00042-xyz")

	store := NewStore(context.Background(), Config{
		Addr:        srv.Addr(),
		Environment: "production",
	})
	defer store.Close()

	hbVal, ok := srv.GetRaw("conductor:prod:startup:revision")
	if !ok || hbVal != "conductor-v3-backend-prod-00042-xyz" {
		t.Fatalf("expected K_REVISION heartbeat, got ok=%v val=%q", ok, hbVal)
	}
}

func TestRedisStore_OptionalAuth(t *testing.T) {
	srv := newMockRESPServer(t, "s3cr3t-pass")
	ctx := context.Background()

	// Valid password connects and writes heartbeat.
	store := NewStore(ctx, Config{
		Addr:        srv.Addr(),
		Password:    "s3cr3t-pass",
		Environment: "development",
		Revision:    "rev-auth-1",
	})
	defer store.Close()

	if _, err := store.Ping(ctx); err != nil {
		t.Fatalf("expected AUTH Ping success, got %v", err)
	}
	if hb, ok := srv.GetRaw("conductor:dev:startup:revision"); !ok || hb != "rev-auth-1" {
		t.Fatalf("expected rev-auth-1 heartbeat, got ok=%v val=%q", ok, hb)
	}

	// Invalid password fails Ping cleanly without leaking the password.
	badStore := NewStore(ctx, Config{
		Addr:        srv.Addr(),
		Password:    "wrong-secret-xyz",
		Environment: "development",
	})
	defer badStore.Close()

	_, err := badStore.Ping(ctx)
	if err == nil {
		t.Fatalf("expected AUTH error with wrong password")
	}
	if strings.Contains(err.Error(), "wrong-secret-xyz") {
		t.Errorf("error must not leak password: %v", err)
	}
}

func TestRedisStore_SocketResetReconnectAndDesyncProtection(t *testing.T) {
	srv := newMockRESPServer(t, "")
	ctx := context.Background()

	store := NewStore(ctx, Config{
		Addr:        srv.Addr(),
		Environment: "test",
		OpTimeout:   200 * time.Millisecond,
	})
	defer store.Close()

	// Warm connection.
	if err := store.Set(ctx, "k", "initial", time.Minute); err != nil {
		t.Fatalf("initial Set failed: %v", err)
	}
	connsBeforeDrop := srv.connCount.Load()

	// 1. Server drops cached connection (EOF): single clean reconnect retry succeeds transparently.
	srv.dropNextConn.Store(true)
	val, hit, err := store.Get(ctx, "k")
	if err != nil || !hit || val != "initial" {
		t.Fatalf("expected transparent single reconnect after EOF, got val=%q hit=%v err=%v", val, hit, err)
	}
	if srv.connCount.Load() <= connsBeforeDrop {
		t.Errorf("expected new TCP connection after EOF drop")
	}

	// 2. Server returns malformed RESP garbage on fresh connection -> parse error, nil socket, clean recovery.
	rs := store.(*RedisStore)
	_ = rs.acquireLock(ctx)
	_ = rs.resetConnLocked()
	rs.releaseLock()

	srv.corruptNext.Store(true)
	_, _, err = store.Get(ctx, "k")
	if err == nil {
		t.Fatalf("expected RESP parse error on corrupt fresh connection")
	}
	_ = rs.acquireLock(ctx)
	stillOpen := rs.conn != nil
	rs.releaseLock()
	if stillOpen {
		t.Fatalf("expected cached net.Conn to be nilled out immediately after RESP parse error")
	}
	val, hit, err = store.Get(ctx, "k")
	if err != nil || !hit || val != "initial" {
		t.Fatalf("expected recovery after parse error, got val=%q hit=%v err=%v", val, hit, err)
	}

	// 3. Timeout enforces min(ctxDeadline, opTimeout), closes socket, and subsequent request recovers.
	_ = rs.acquireLock(ctx)
	_ = rs.resetConnLocked()
	rs.releaseLock()

	srv.stallNext.Store(350)
	shortCtx, cancel := context.WithTimeout(ctx, 80*time.Millisecond)
	defer cancel()
	start := time.Now()
	_, err = store.Ping(shortCtx)
	elapsed := time.Since(start)
	if err == nil {
		t.Fatalf("expected timeout error when server stalls")
	}
	if elapsed > 300*time.Millisecond {
		t.Errorf("expected Ping to honor 80ms ctx deadline, took %v", elapsed)
	}
	_ = rs.acquireLock(ctx)
	stillOpen = rs.conn != nil
	rs.releaseLock()
	if stillOpen {
		t.Fatalf("expected cached net.Conn to be nilled out after timeout")
	}
	if _, err := store.Ping(ctx); err != nil {
		t.Fatalf("expected clean reconnect after timeout, got %v", err)
	}
}

func TestRedisStore_ContextAwareLockContentionAndHealthySocketPreservation(t *testing.T) {
	srv := newMockRESPServer(t, "")
	ctx := context.Background()

	store := NewStore(ctx, Config{
		Addr:        srv.Addr(),
		Environment: "test",
		OpTimeout:   2 * time.Second,
	})
	defer store.Close()

	if err := store.Set(ctx, "k", "alive", time.Minute); err != nil {
		t.Fatalf("initial Set failed: %v", err)
	}
	connsBefore := srv.connCount.Load()

	// Goroutine 1 holds the RedisStore semaphore while waiting on a 350ms-stalled reply.
	srv.stallNext.Store(350)
	holderDone := make(chan error, 1)
	go func() {
		val, hit, err := store.Get(ctx, "k")
		if err != nil {
			holderDone <- err
			return
		}
		if !hit || val != "alive" {
			holderDone <- fmt.Errorf("unexpected holder Get result: hit=%v val=%q", hit, val)
			return
		}
		holderDone <- nil
	}()

	// Wait deterministically until the server is actually processing the stalled command.
	select {
	case <-srv.stallStartedCh:
	case <-time.After(time.Second):
		t.Fatalf("timed out waiting for stalled holder command to reach mock server")
	}

	// Goroutine 2 runs Ping with an 80ms deadline while Goroutine 1 holds the lock for 350ms.
	pingCtx, cancel := context.WithTimeout(ctx, 80*time.Millisecond)
	defer cancel()
	start := time.Now()
	_, pingErr := store.Ping(pingCtx)
	elapsed := time.Since(start)

	if !errors.Is(pingErr, context.DeadlineExceeded) {
		t.Fatalf("expected context.DeadlineExceeded while lock contended, got %v", pingErr)
	}
	if elapsed >= 200*time.Millisecond {
		t.Errorf("expected contended Ping to fail within < 200ms, took %v", elapsed)
	}

	// Wait for Goroutine 1 to complete cleanly on the healthy socket.
	if err := <-holderDone; err != nil {
		t.Fatalf("holder Get failed: %v", err)
	}

	// Expired/cancelled waiter must NEVER have torn down the healthy connection.
	if _, err := store.Ping(ctx); err != nil {
		t.Fatalf("subsequent healthy Ping failed: %v", err)
	}
	if srv.connCount.Load() != connsBefore {
		t.Errorf("expired waiter tore down healthy TCP connection: conns before=%d after=%d", connsBefore, srv.connCount.Load())
	}
}

func TestRedisStore_AfterFuncCancelSynchronizationOnReusedSocket(t *testing.T) {
	srv := newMockRESPServer(t, "")
	baseCtx := context.Background()

	store := NewStore(baseCtx, Config{
		Addr:        srv.Addr(),
		Environment: "test",
		OpTimeout:   2 * time.Second,
	})
	defer store.Close()

	if err := store.Set(baseCtx, "sync-key", "ok-value", time.Minute); err != nil {
		t.Fatalf("initial Set failed: %v", err)
	}

	// Rapidly race context cancellation against command completion, then immediately reuse
	// the socket with a healthy uncancelled context. Without synchronized AfterFunc cleanup,
	// a lingering callback from iteration i would overwrite the socket deadline during iteration i's
	// immediate follow-up Get on the reused connection.
	for i := 0; i < 100; i++ {
		cctx, cancel := context.WithCancel(baseCtx)
		done := make(chan struct{})
		go func() {
			defer close(done)
			_, _, _ = store.Get(cctx, "sync-key")
		}()
		cancel()
		<-done

		val, hit, err := store.Get(baseCtx, "sync-key")
		if err != nil || !hit || val != "ok-value" {
			t.Fatalf("iteration %d: follow-up Get on reused socket failed after prior cancel race: hit=%v val=%q err=%v", i, hit, val, err)
		}
	}
}

func TestRedisStore_UnreachableStartupDegradesGracefullyAndRecovers(t *testing.T) {
	// Reserve and release an ephemeral port so startup dial fails fast.
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatalf("failed to allocate ephemeral port: %v", err)
	}
	deadAddr := ln.Addr().String()
	_ = ln.Close()

	ctx := context.Background()
	store := NewStore(ctx, Config{
		Addr:        deadAddr,
		Environment: "production",
		OpTimeout:   250 * time.Millisecond,
	})
	defer store.Close()

	if store.Mode() != ModeMemorystore {
		t.Fatalf("expected ModeMemorystore even when unreachable at startup, got %q", store.Mode())
	}
	if _, err := store.Ping(ctx); err == nil {
		t.Fatalf("expected Ping error while Redis port is unreachable")
	}

	// Bring up a mock server on the same address and verify retryable Ping() recovers cleanly.
	_ = newMockRESPServerOnAddr(t, deadAddr, "")
	if _, err := store.Ping(ctx); err != nil {
		t.Fatalf("expected Ping recovery once Redis becomes reachable on %s, got %v", deadAddr, err)
	}
}

func TestRedisStore_ConcurrentGoroutines(t *testing.T) {
	srv := newMockRESPServer(t, "")
	ctx := context.Background()

	store := NewStore(ctx, Config{
		Addr:        srv.Addr(),
		Environment: "test",
	})
	defer store.Close()

	var wg sync.WaitGroup
	errCh := make(chan error, 32)
	for i := 0; i < 8; i++ {
		wg.Add(1)
		go func(id int) {
			defer wg.Done()
			key := fmt.Sprintf("concurrent:%d", id)
			for j := 0; j < 15; j++ {
				want := fmt.Sprintf("payload-%d-%d", id, j)
				if err := store.Set(ctx, key, want, 5*time.Second); err != nil {
					errCh <- err
					return
				}
				got, hit, err := store.Get(ctx, key)
				if err != nil || !hit || got != want {
					errCh <- fmt.Errorf("mismatch for %s: hit=%v got=%q want=%q err=%v", key, hit, got, want, err)
					return
				}
			}
			if _, err := store.Ping(ctx); err != nil {
				errCh <- err
				return
			}
			if err := store.Delete(ctx, key); err != nil {
				errCh <- err
			}
		}(i)
	}
	wg.Wait()
	close(errCh)

	for err := range errCh {
		t.Errorf("concurrent Redis error: %v", err)
	}
}
