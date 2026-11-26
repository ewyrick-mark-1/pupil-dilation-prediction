"""Session state machine: what happens when, and why the session ended.

Pure logic over injected collaborators so it can be tested with a fake clock:
  vr:    set_mode("gray" | "white" | "saved"), haptic()
  audio: load(path), play(on_event), stop(), finished, error
  log:   event(t_ns, name, detail), close()
The app calls tick() once per rendered frame.
"""
SELECT, ADAPT, SYNC_FLASH, AUDIO, POST_BASELINE, END_FLASH, DONE = (
    "SELECT", "ADAPT", "SYNC_FLASH", "AUDIO", "POST_BASELINE", "END_FLASH", "DONE")
S = 1_000_000_000


class Session:
    def __init__(self, cfg, clock, vr, audio):
        self.cfg, self.clock, self.vr, self.audio = cfg, clock, vr, audio
        self.state = SELECT
        self.end_reason = None
        self.log = None
        self._audio_path = None
        self._limit_ns = 0
        self._state_t0 = 0
        self._next_sync = 0
        self._white = False
        self._flash_k = None
        self._mw_count = 0

    @property
    def running(self):
        return self.state not in (SELECT, DONE)

    def start(self, log, audio_path, limit_s):
        if self.state != SELECT:
            raise RuntimeError(f"start() in state {self.state}")
        self.log, self._audio_path = log, audio_path
        self._limit_ns = int(limit_s * S)
        self._sync(self.clock.now_ns())
        try:
            self.audio.load(audio_path)   # decode now: it takes seconds and must not stall AUDIO onset
        except Exception as e:
            self.state = ADAPT            # running, so end() does its work
            self.end("audio_error", f"audio load failed: {type(e).__name__}: {e}")
            return
        now = self.clock.now_ns()
        self.vr.set_mode("gray")
        self._enter(ADAPT, now)

    def tick(self):
        if not self.running:
            return
        now = self.clock.now_ns()
        if now >= self._next_sync:
            self._sync(now)
        elapsed = now - self._state_t0
        c = self.cfg
        if self.state == ADAPT:
            if elapsed >= c.adapt_s * S:
                self._enter(SYNC_FLASH, now)
        elif self.state == SYNC_FLASH:
            if self._flash_schedule(elapsed, now, 0):
                self._enter(AUDIO, now)
        elif self.state == AUDIO:
            if self.audio.error:
                self.end("audio_error", self.audio.error)
            elif self.audio.finished:
                self._end_audio("audio_end", now)
            elif elapsed >= self._limit_ns:
                self._end_audio("time_limit", now)
        elif self.state == POST_BASELINE:
            if elapsed >= c.post_baseline_s * S:
                self._enter(END_FLASH, now)
        elif self.state == END_FLASH:
            if self._flash_schedule(elapsed, now, c.flash_count):   # indices continue after the start flashes
                self.end(self.end_reason)

    def mind_wander(self) -> bool:
        if self.state != AUDIO:
            return False
        self._mw_count += 1
        self.log.event(self.clock.now_ns(), "mind_wander", str(self._mw_count))
        self.vr.haptic()
        return True

    def manual_stop(self):
        if self.state in (POST_BASELINE, END_FLASH):
            self.end(self.end_reason)
        else:
            self.end("manual")

    def end(self, reason, detail=""):
        if not self.running:
            return
        now = self.clock.now_ns()
        self.end_reason = reason
        if self._white:
            self.log.event(now, "flash_off", str(self._flash_k))
        self._white = False
        self.state = DONE
        try:
            self.audio.stop()
        except Exception as e:
            self.log.event(now, "error", f"audio.stop failed: {type(e).__name__}: {e}")
        try:
            self.vr.set_mode("saved")
        except Exception as e:
            self.log.event(now, "error", f"vr.set_mode failed: {type(e).__name__}: {e}")
        if detail:
            self.log.event(now, "error", detail)
        self.log.event(now, "state", DONE)
        self.log.event(now, "session_end", reason)
        self.log.close()

    def _enter(self, state, now):
        self.state, self._state_t0 = state, now
        self.log.event(now, "state", state)
        if state == AUDIO:
            try:
                self.audio.play(self.log.event)
            except Exception as e:
                self.end("audio_error", f"{type(e).__name__}: {e}")

    def _end_audio(self, reason, now):
        self.audio.stop()
        self.end_reason = reason
        self.log.event(now, "audio_phase_end", reason)
        self._enter(POST_BASELINE, now)

    def _flash_schedule(self, elapsed, now, first_index):
        """Drive the flash_count x flash_on_s flashes, one per flash_interval_s, for a flash phase
        that began `elapsed` ago. Returns True once the phase's schedule is over."""
        c = self.cfg
        interval = int(c.flash_interval_s * S)
        k = elapsed // interval
        if k >= c.flash_count:
            self._set_white(False, now)
            return True
        self._set_white(elapsed - k * interval < c.flash_on_s * S, now, first_index + k)
        return False

    def _set_white(self, on, now, k=None):
        if on == self._white:
            return
        self._white = on
        if on:
            self._flash_k = k
        self.vr.set_mode("white" if on else "gray")
        self.log.event(now, "flash_on" if on else "flash_off", str(self._flash_k))

    def _sync(self, now):
        self.log.event(now, "clock_sync", str(self.clock.wall_ns()))
        self._next_sync = now + int(self.cfg.clock_sync_s * S)
