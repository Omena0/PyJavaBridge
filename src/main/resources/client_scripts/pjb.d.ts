// Type definitions for PyJavaBridge client scripts (proto-v2)
// Drop this file next to your JS scripts and enable checkJs in jsconfig.json.

type PjbJson = null | boolean | number | string | PjbJson[] | { [key: string]: PjbJson };
type PjbHandler<T = any> = (payload: T) => any;
type PjbColor = number | string;

interface PjbCallError extends Error {
  code: string;
  value?: unknown;
}

interface PjbResource {
  name: string;
  hash: string;
  content_type: string;
  /** Base64-encoded resource data. */
  data: string;
}

interface PjbPlayer {
  name: string;
  uuid: string;
  health: number;
  pos: { x: number; y: number; z: number };
  velocity: { x: number; y: number; z: number };
  yaw: number;
  pitch: number;
  getPos(): Promise<{ x: number; y: number; z: number }>;
  getVelocity(): Promise<{ x: number; y: number; z: number }>;
  getName(): Promise<string>;
  getHealth(): Promise<number>;
  getUuid(): Promise<string>;
  getYaw(): Promise<number>;
  getPitch(): Promise<number>;
  setPos(value: { x: number; y: number; z: number }): unknown;
  setVelocity(value: { x: number; y: number; z: number }): unknown;
  setYaw(value: number): unknown;
  setPitch(value: number): unknown;
}

interface PjbDrawHandle {
  handle: string;
  width?: number;
  height?: number;
  raw?: unknown;
  update(options: Record<string, unknown>): PjbDrawHandle;
  remove(): unknown;
}

interface Pjb2D {
  line(options: Record<string, unknown>): unknown;
  rect(options: Record<string, unknown>): unknown;
  circle(options: Record<string, unknown>): unknown;
  text(options: Record<string, unknown>): PjbDrawHandle;
  update(handle: string | PjbDrawHandle, options: Record<string, unknown>): unknown;
  remove(handle: string | PjbDrawHandle): unknown;
  image: {
    show(options: Record<string, unknown>): PjbDrawHandle;
    update(handle: string | PjbDrawHandle, options: Record<string, unknown>): unknown;
    remove(handle: string | PjbDrawHandle): unknown;
  };
}

interface Pjb3D {
  line(options: Record<string, unknown>): unknown;
  rect(options: Record<string, unknown>): unknown;
  ball(options: Record<string, unknown>): unknown;
  text(options: Record<string, unknown>): unknown;
  image(options: Record<string, unknown>): unknown;
}

interface PjbMenu {
  handle: string;
  components: unknown[];
  add_button(text: string, x: number, y: number, w: number, h: number, fn?: PjbHandler): unknown;
  add_label(text: string, x: number, y: number): unknown;
  add_checkbox(text: string, x: number, y: number, checked: boolean, fn?: PjbHandler): unknown;
  add_slider(x: number, y: number, w: number, min: number, max: number, value: number, fn?: PjbHandler): unknown;
  add_textbox(x: number, y: number, w: number, text: string, fn?: PjbHandler): unknown;
  add_progress(x: number, y: number, w: number, value: number): unknown;
  add_dropdown(x: number, y: number, w: number, options: string[], value: string, fn?: PjbHandler): unknown;
  add_listbox(x: number, y: number, w: number, h: number, items: string[], fn?: PjbHandler): unknown;
  add_image(x: number, y: number, w: number, h: number, texture: string): unknown;
  add_icon_button(x: number, y: number, w: number, h: number, icon: string, fn?: PjbHandler): unknown;
  add_toggle(text: string, x: number, y: number, checked: boolean, fn?: PjbHandler): unknown;
  add_spinner(x: number, y: number, value: number, fn?: PjbHandler): unknown;
  add_colorpicker(x: number, y: number, color: PjbColor, fn?: PjbHandler): unknown;
  add_canvas(x: number, y: number, w: number, h: number): unknown;
  add_tabs(x: number, y: number, w: number, tabs: string[]): unknown;
  add_panel(x: number, y: number, w: number, h: number): unknown;
  add_tooltip(component: unknown, text: string): unknown;
  open(): unknown;
  close(): unknown;
  destroy(): unknown;
}

interface PjbInventory {
  list(): Promise<unknown[]>;
  get(slot: number): Promise<unknown | null>;
  set(slot: number, item: unknown): Promise<unknown>;
  clear(slot?: number): Promise<unknown>;
  items(): Promise<unknown[]>;
}

interface PjbApi {
  capabilities(names: string[]): void;
  declare(names: string[]): void;
  call(op: string, args?: Record<string, unknown>): any;
  request(key: string | Record<string, unknown>): any;
  log(...messages: unknown[]): void;
  logger(name?: string): { info(message: unknown): unknown; warn(message: unknown): unknown; error(message: unknown): unknown };
  now(): number;

  setTimeout(fn: (...args: any[]) => void, ms: number, ...args: any[]): number;
  clearTimeout(id: number): void;
  setInterval(fn: (...args: any[]) => void, ms: number, ...args: any[]): number;
  clearInterval(id: number): void;
  timers: { setTimeout: PjbApi["setTimeout"]; clearTimeout: PjbApi["clearTimeout"]; setInterval: PjbApi["setInterval"]; clearInterval: PjbApi["clearInterval"] };

  on<T = any>(event: string, handler: PjbHandler<T>): PjbHandler<T>;
  off<T = any>(event: string, handler: PjbHandler<T>): void;
  emit(event: string, payload?: any): void;
  events: PjbApi;

  network: { send(channel: string, payload?: any): any; custom: { send(channel: string, payload?: any): any } };
  chat: { send(message: string): any; sendClient(message: string): any };
  command(command: string): any;
  commands: { register(name: string, handler: PjbHandler): any; unregister(): void };
  register_command: PjbApi["commands"]["register"];
  unregister_command: PjbApi["commands"]["unregister"];

  keybinds: { register(bind: string, key: string, handler: PjbHandler): any; unregister(bind: string): any };
  keybind_register: PjbApi["keybinds"]["register"];
  keybind_unregister: PjbApi["keybinds"]["unregister"];

  audio: { play(options: Record<string, unknown>): any; stop(id: string): any };
  audioStream: {
    start(options: Record<string, unknown>): any;
    stop(id: string): any;
    setVolume(id: string, volume: number): any;
    pause(id: string): any;
    resume(id: string): any;
  };
  microphone: {
    start(options?: Record<string, unknown>): any;
    stop(id: string): any;
    setMute(muted: boolean): any;
    getState(): any;
    level: { subscribe(handler: PjbHandler): any; unsubscribe(handler: PjbHandler): any };
    vad: { set(options: Record<string, unknown>): any };
  };
  voice: { subscribe(handler: PjbHandler): any; unsubscribe(handler: PjbHandler): any };

  draw_2d: Pjb2D;
  draw2d: Pjb2D;
  draw2D: Pjb2D;
  draw_3d: Pjb3D;
  draw3d: Pjb3D;
  hud: {
    text(options: Record<string, unknown>): PjbDrawHandle;
    update(handle: string | PjbDrawHandle, options: Record<string, unknown>): unknown;
    remove(handle: string | PjbDrawHandle): unknown;
  };

  raycast(options: Record<string, unknown>): any;
  rayCast: PjbApi["raycast"];
  raycast_cast: PjbApi["raycast"];
  entities: { list(options?: Record<string, unknown>): any; query(options?: Record<string, unknown>): any };
  entities_list: PjbApi["entities"]["list"];
  entities_query: PjbApi["entities"]["query"];
  particles: { spawn(options: Record<string, unknown>): any };
  spawn_particle: PjbApi["particles"]["spawn"];
  metrics: { get(): any };

  ui: {
    create(options: Record<string, unknown>): any;
    open(handle: string | { handle: string }): any;
    close(handle: string | { handle: string }): any;
    destroy(handle: string | { handle: string }): any;
    prompt: { confirm(options: Record<string, unknown>): any };
  };
  texture: {
    upload(options: Record<string, unknown>): any;
    destroy(handle: string): any;
    atlas: { create(options: Record<string, unknown>): any };
  };
  animate: { start(options: Record<string, unknown>): any; stop(handle: string | { handle: string }): any };
  menu(title: string, width: number, height: number, modal: boolean): PjbMenu;

  client: PjbPlayer & {
    pref: { get(key: string): Promise<any>; set(key: string, value: any): Promise<any> };
    send(message: string): any;
    sendClient(message: string): any;
    command(command: string): any;
  };
  preferences: PjbApi["client"]["pref"];
  Player(): PjbPlayer;
  resources: { fetch(name: string): Promise<PjbResource> };

  inventory(): PjbInventory;
  Inventory: PjbApi["inventory"];
  storage: {
    set(key: string, value: any): any;
    get(key: string): any;
    delete(key: string): any;
    list(): any;
  };
  script: {
    control: {
      start(name: string): any;
      stop(name: string): any;
      reload(name: string): any;
    };
  };
}

declare const pjb: PjbApi;
interface Console {
  log(...data: any[]): void;
  info(...data: any[]): void;
  warn(...data: any[]): void;
  error(...data: any[]): void;
}
declare const console: Console;
