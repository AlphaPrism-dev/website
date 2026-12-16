// Dedicated worker. No guest operation reaches the host file system, network or camera.
// The device services below mirror the upstream mods/ilce_7m3/color/*/test_*_unicorn.py fixtures.
"use strict";
importScripts("unicorn_arm.js");
const engine = MUnicorn();
const base = 0x50000000,
  stop = base + 0xff000,
  stack = 0x50400000,
  heap = 0x50200000;
const osd = 0x51000000,
  planeSize = 640 * 480 * 2,
  eventPtr = heap + 0x90000;
const maps = new TextEncoder().encode(
  "51000000-51096000 rw-s 22a80000 00:0f 0 /dev/mem\n51100000-51196000 rw-s 22b16000 00:0f 0 /dev/mem\n",
);
const events = {
  ok: 0x15010062,
  up: 0x15010072,
  down: 0x15010082,
  right: 0x15010092,
  left: 0x150100a2,
  menu: 0x15010112,
  post: 0x15010102,
};
const bytes = (values) => new Uint8Array(new Uint32Array(values).buffer);
const text = new TextDecoder();
class Guest {
  constructor(u, mod) {
    this.mod = mod;
    const a = (this.cpu = new u.Unicorn(u.ARCH_ARM, u.MODE_THUMB));
    this.reg = (r) => a.reg_read_i32(u["ARM_REG_" + r]) >>> 0;
    this.set = (r, v) => a.reg_write_i32(u["ARM_REG_" + r], v);
    this.map = (p, n) => a.mem_map(p, n, u.PROT_ALL);
    this.map(base, 0x100000);
    this.map(stack - 0x10000, 0x10000);
    const code = Uint8Array.from(atob(mod.code), (c) => c.charCodeAt(0));
    this.data = base + code.length;
    a.mem_write(base, code);
    this.set("C1_C0_2", this.reg("C1_C0_2") | (15 << 20));
    this.set("FPEXC", 1 << 30);
    this.log = "";
    a.hook_add(u.HOOK_INTR, (_, n) => {
      if (n !== 2) throw Error("Unexpected guest interrupt " + n);
      this.set("R0", this.syscall(this.reg("R7")));
    });
    if (mod.keys) {
      this.map(heap, 0x100000);
      this.map(osd, 0x200000);
      this.map(0x50600000, 0x10000);
      if (mod.fixture) {
        this.map(0x04720000, 0x1e0000);
        this.map(0x05000000, 0x10000);
        for (const [p, values] of mod.fixture) a.mem_write(p, bytes(values));
      } else this.model(u);
    }
  }
  syscall(n) {
    const fd = this.reg("R0"),
      p = this.reg("R1"),
      len = this.reg("R2"),
      a = this.cpu;
    switch (n) {
      case 5: {
        const path = text.decode(a.mem_read(fd, 64)).split("\0")[0];
        if (path === "/proc/self/maps") {
          this.pos = 0;
          return 10;
        }
        return path === "/dev/mem" ? 20 : 30;
      }
      case 3: {
        if (fd !== 10) return 0;
        const part = maps.slice(this.pos, this.pos + len);
        this.pos += part.length;
        if (part.length) a.mem_write(p, part);
        return part.length;
      }
      case 4:
        this.log = (this.log + text.decode(a.mem_read(p, Math.min(len, 256)))).slice(-240);
        return len;
      case 192:
        return this.reg("R4") === 0xffffffff ? 0x50600000 : this.reg("R5") * 4096;
      case 120:
        return -1; // Static background. No camera compositor to repaint over the picker.
      case 6:
      case 91:
      case 144:
      case 162:
      case 175:
        return 0;
      default:
        throw Error("Unsupported guest service " + n);
    }
  }
  model(u) {
    // Stub the camera's view model and return from its event queue. No Sony libraries.
    const a = this.cpu,
      model = heap + 0x80000;
    this.map(0x144c0000, 0x10000);
    this.map(0x149ab000, 0x2000);
    this.map(0x06b23000, 0x1000);
    a.mem_write(0x149abc55, new TextEncoder().encode("@M00B\0"));
    a.mem_write(model, bytes([model + 256]));
    a.mem_write(model + 256 + 68, bytes([model + 513]));
    const ret = [0x70, 0x47];
    a.mem_write(model + 512, [1, 32, ...ret]);
    for (const p of [0x144c467c, 0x144c9230, 0x144c87b8, 0x144c6a58])
      a.mem_write(p, [30, 255, 47, 225]); // ARM bx lr
    for (const p of [0x144cd7cc, 0x144cd950]) a.mem_write(p, ret);
    a.mem_write(0x06b23f94, [4, 176, 189, 232, 240, 129]); // unwind the guest's event forwarding frame
    a.hook_add(u.HOOK_CODE, () => this.set("R0", model), null, 0x144cd950, 0x144cd951);
    a.hook_add(
      u.HOOK_CODE,
      () => {
        const address = this.alloc;
        this.alloc += Math.ceil(this.reg("R0") / 16) * 16;
        if (this.alloc >= model) throw Error("Model allocation limit");
        this.set("R0", address);
      },
      null,
      0x144c467c,
      0x144c467d,
    );
  }
  call(offset, ...args) {
    this.alloc = heap;
    this.set("SP", stack - 64);
    this.set("LR", stop | 1);
    args.forEach((v, i) => this.set("R" + i, v));
    this.cpu.emu_start((base + offset) | 1, stop, 0, 8000000);
    if (this.reg("PC") !== stop || this.reg("SP") !== stack - 64) throw Error("Incomplete guest call");
  }
  key(k) {
    const event = bytes([0, events[k], 256]);
    this.cpu.mem_write(eventPtr, event);
    if (this.mod.fixture) this.call(this.mod.keys, eventPtr);
    else this.call(this.mod.keys, heap, eventPtr, 1);
  }
  run({ reason, options, key }) {
    const m = this.mod;
    this.log = "";
    if (key) this.key(key);
    else {
      if (m.n) this.cpu.mem_write(this.data + m.cfg, options.slice(0, m.n));
      this.call([m.off, m.on, m.change][reason], reason);
    }
    const result = { log: this.log.trim() };
    if (m.get) {
      const get = (i) => {
        this.call(m.get, i);
        return new Float64Array(bytes([this.reg("R0"), this.reg("R1")]).buffer)[0];
      };
      result.state = { phase: get(0), frames: get(3), limit: get(22) };
    }
    if (m.keys) {
      const state = new Uint32Array(this.cpu.mem_read(this.data, 32).buffer);
      result.state = { armed: !!state[1], index: state[4] };
      if (m.fixture && reason === 1 && !state[7]) throw Error("Film fixture rejected");
      result.pixels = this.cpu.mem_read(osd, planeSize);
    }
    return result;
  }
}
const guests = new Map();
self.onmessage = async ({ data }) => {
  const { id, mod } = data;
  try {
    const u = await engine;
    if (!guests.has(id)) guests.set(id, new Guest(u, mod));
    const result = guests.get(id).run(data);
    self.postMessage({ id, ...result }, result.pixels ? [result.pixels.buffer] : []);
  } catch (error) {
    self.postMessage({ id, error: String(error) });
  }
};
