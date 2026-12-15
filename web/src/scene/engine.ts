// Motor 3D imperativo da loja (Three.js). 1 m = 1 unidade, Y vertical, piso em y=0.
// Origem no canto superior esquerdo da planta; X para a direita, Z em direção à entrada.
// Sem texturas, modelos externos ou rede.
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { CSS2DObject, CSS2DRenderer } from 'three/examples/jsm/renderers/CSS2DRenderer.js';
import type { Frame, Gondola, Store } from '../replay/types';
import { avatarPose, type AvatarPose } from './pose';

export type ViewMode = 'orbita' | 'superior';

export interface SceneEngineOptions {
  onSelect(id: string | null): void;
  /** Texto sobre o avatar; o ID de seleção continua V01. */
  rotuloAvatar?: string;
  /** Sem o avatar V01: os clientes chegam por setVisitantes. */
  multiplos?: boolean;
}

export interface VisitanteCena {
  id: string;
  /** Trajeto do cliente; trocar a referência só quando houver pontos novos. */
  frames: readonly Frame[];
  cart: Record<string, number>;
}

const COR_GRAFITE = 0x2b2f36;
const COR_LARANJA = 0xff792f;
const ID_AVATAR = 'V01';

const ALTURA_GONDOLA = 1.6;
const NIVEIS = 4;
/** Altura (m) da face superior de cada prateleira. */
const TOPO_NIVEL = [0.15, 0.51, 0.87, 1.23];
const PACOTE = { x: 0.34, y: 0.26, z: 0.28 };

const VAO_M = 1.5;
const ALTURA_PAREDE = 0.5;

// Sudoeste e elevada: enxerga a face -X das gôndolas, onde ficam as embalagens e o cliente.
const CAMERA_HOME = new THREE.Vector3(-1.5, 11, 15.5);
/** Aspecto (largura/altura) a partir do qual a visão geral cabe sem afastar a câmera. */
const ASPECTO_REFERENCIA = 1.6;

/** Posição da visão geral afastada o suficiente para a planta caber em telas estreitas. */
function posicaoCasa(aspecto: number): THREE.Vector3 {
  const fator = Math.max(1, ASPECTO_REFERENCIA / Math.max(aspecto, 0.3));
  return ALVO_HOME.clone().add(CAMERA_HOME.clone().sub(ALVO_HOME).multiplyScalar(fator));
}
const ALVO_HOME = new THREE.Vector3(6, 0, 4.5);
const ALTURA_TOP = 30;
const DURACAO_TRANSICAO_MS = 400;

const ZERO = new THREE.Matrix4().makeScale(0, 0, 0);
const BAIXO = new THREE.Vector3(0, -1, 0);

const NOMES_SKU: Record<string, string> = { cafe: 'Café', arroz: 'Arroz', leite: 'Leite' };
const COR_SKU: Record<string, number> = { cafe: 0x7a4a2a, arroz: 0xe8dcc0, leite: 0x7fb6e6 };
const COR_SKU_PADRAO = 0xb0b6c0;
const CAMISAS = [0x2e7d9a, 0x7b4fa3, 0x3a7d44, 0xa33b4f, 0x8a6d1f, 0x46536b];

const naoSelecionavel = (o: THREE.Object3D): void => {
  o.raycast = () => undefined;
};

const clamp = (v: number, lo: number, hi: number): number => Math.min(hi, Math.max(lo, v));

/** Menor diferença angular (a → b) em (-π, π]. */
function difAngulo(a: number, b: number): number {
  let d = (b - a) % (2 * Math.PI);
  if (d > Math.PI) d -= 2 * Math.PI;
  if (d < -Math.PI) d += 2 * Math.PI;
  return d;
}

const nomeSku = (sku: string): string => NOMES_SKU[sku] ?? sku.charAt(0).toUpperCase() + sku.slice(1);

function rotuloGondola(g: Gondola): string {
  return g.sku ? `${g.id} • ${nomeSku(g.sku)}` : `${g.id} • Mista (sem contagem)`;
}

interface GondolaView {
  id: string;
  data: Gondola;
  group: THREE.Group;
  frameMaterials: THREE.MeshStandardMaterial[];
  outline: THREE.LineSegments;
  pack: THREE.InstancedMesh | null;
  base: THREE.Matrix4[];
  /** Quantidade de instâncias atualmente visíveis. */
  visible: number;
}

interface Transicao {
  t0: number;
  fromPos: THREE.Vector3;
  toPos: THREE.Vector3;
  fromTarget: THREE.Vector3;
  toTarget: THREE.Vector3;
  fromZoom: number;
  toZoom: number;
}

interface PartesAvatar {
  root: THREE.Group;
  body: THREE.Group;
  torso: THREE.Group;
  coxaE: THREE.Group;
  coxaD: THREE.Group;
  joelhoE: THREE.Group;
  joelhoD: THREE.Group;
  ombroE: THREE.Group;
  ombroD: THREE.Group;
  cotoveloE: THREE.Group;
  cotoveloD: THREE.Group;
  cestaPivo: THREE.Group;
  caixas: THREE.Mesh[];
  anel: THREE.Mesh;
  materiais: THREE.MeshStandardMaterial[];
}

interface Visitante {
  partes: PartesAvatar;
  pose: AvatarPose | null;
  yawAtual: number;
  yawIniciado: boolean;
  amplitudeAndar: number;
  cart: Record<string, number> | null;
}

const MAX_CAIXAS_CESTA = 8;

export class SceneEngine {
  private readonly container: HTMLElement;
  private readonly store: Store;
  private readonly onSelect: (id: string | null) => void;
  private readonly rotuloAvatar: string;

  private readonly renderer: THREE.WebGLRenderer;
  private readonly labelRenderer: CSS2DRenderer;
  private readonly scene = new THREE.Scene();
  private readonly persp: THREE.PerspectiveCamera;
  private readonly ortho: THREE.OrthographicCamera;
  private readonly controls: OrbitControls;
  private readonly topControls: OrbitControls;
  private readonly raycaster = new THREE.Raycaster();

  private readonly gondolas: GondolaView[] = [];
  private readonly materialSku = new Map<string, THREE.MeshStandardMaterial>();
  private readonly materialCaixaNeutra = new THREE.MeshStandardMaterial({ color: COR_SKU_PADRAO, roughness: 0.8 });
  private readonly visitantes = new Map<string, Visitante>();
  private readonly pickables: THREE.Object3D[] = [];

  private view: ViewMode = 'orbita';
  private reduced = false;
  /** Verdadeiro até o operador mover a câmera: o redimensionamento reenquadra a visão geral. */
  private emCasa = true;
  private selecionado: string | null = null;
  private transicao: Transicao | null = null;
  private pointerDown: { x: number; y: number } | null = null;
  private rafId = 0;
  private ultimoTick = 0;
  private resizeObserver: ResizeObserver | null = null;
  private disposed = false;

  constructor(container: HTMLElement, store: Store, opts: SceneEngineOptions) {
    this.container = container;
    this.store = store;
    this.onSelect = opts.onSelect;
    this.rotuloAvatar = opts.rotuloAvatar ?? ID_AVATAR;

    try {
      this.renderer = new THREE.WebGLRenderer({ antialias: true });
    } catch (e) {
      const motivo = e instanceof Error ? e.message : String(e);
      throw new Error(`WebGL indisponível: ${motivo}`);
    }
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;
    this.renderer.setClearColor(0xe4e8ed);
    container.appendChild(this.renderer.domElement);

    this.labelRenderer = new CSS2DRenderer();
    const ld = this.labelRenderer.domElement;
    ld.style.position = 'absolute';
    ld.style.top = '0';
    ld.style.left = '0';
    ld.style.pointerEvents = 'none';
    container.appendChild(ld);

    this.persp = new THREE.PerspectiveCamera(45, 1, 0.1, 150);
    this.persp.position.copy(CAMERA_HOME);
    this.ortho = new THREE.OrthographicCamera(-8, 8, 6, -6, 0.1, 100);
    this.ortho.up.set(0, 0, -1); // topo da tela = Z menor (fundo da loja); X cresce para a direita
    this.ortho.position.set(ALVO_HOME.x, ALTURA_TOP, ALVO_HOME.z);
    this.ortho.lookAt(ALVO_HOME);

    const dom = this.renderer.domElement;
    this.controls = new OrbitControls(this.persp, dom);
    this.controls.target.copy(ALVO_HOME);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.1;
    this.controls.maxPolarAngle = Math.PI / 2 - 0.06; // não atravessa o piso
    this.controls.minDistance = 3;
    this.controls.maxDistance = 32;
    this.controls.screenSpacePanning = false;
    this.controls.update();

    this.topControls = new OrbitControls(this.ortho, dom);
    this.topControls.target.copy(ALVO_HOME);
    this.topControls.enableRotate = false;
    this.topControls.enableDamping = true;
    this.topControls.dampingFactor = 0.1;
    this.topControls.minZoom = 0.6;
    this.topControls.maxZoom = 6;
    this.topControls.mouseButtons.LEFT = THREE.MOUSE.PAN;
    this.topControls.touches.ONE = THREE.TOUCH.PAN;
    this.topControls.enabled = false;
    this.topControls.update();

    this.controls.addEventListener('start', this.aoInteragir);
    this.topControls.addEventListener('start', this.aoInteragir);

    this.construirLuzes();
    this.construirPiso();
    this.construirParedes();
    this.construirMarcadores();
    for (const g of store.gondolas) this.gondolas.push(this.construirGondola(g));
    for (const c of store.cameras) this.construirCamera(c.id, c.xyz);
    this.pickables.push(...this.gondolas.map((g) => g.group));
    if (!opts.multiplos) this.criarVisitante(ID_AVATAR, this.rotuloAvatar);

    dom.addEventListener('pointerdown', this.aoPressionar);
    dom.addEventListener('pointerup', this.aoSoltar);

    if (typeof ResizeObserver !== 'undefined') {
      this.resizeObserver = new ResizeObserver(() => this.redimensionar());
      this.resizeObserver.observe(container);
    }
    this.redimensionar();

    this.ultimoTick = performance.now();
    this.rafId = requestAnimationFrame(this.laco);
  }

  // ───────────────────────── API pública ─────────────────────────

  /** Aplica a pose do avatar no instante t (ms) do replay. */
  update(frames: readonly Frame[], t: number): void {
    if (this.disposed || frames.length === 0) return;
    const v = this.visitantes.get(ID_AVATAR);
    if (v) v.pose = avatarPose(frames, t, this.store);
  }

  /** Vários clientes: cria quem entrou, remove quem saiu e atualiza pose e cesta dos demais. */
  setVisitantes(lista: readonly VisitanteCena[], t: number): void {
    if (this.disposed) return;
    const presentes = new Set(lista.map((v) => v.id));
    for (const id of [...this.visitantes.keys()]) if (!presentes.has(id)) this.removerVisitante(id);
    for (const { id, frames, cart } of lista) {
      const v = this.visitantes.get(id) ?? this.criarVisitante(id, id);
      v.pose = avatarPose(frames, t, this.store);
      if (v.cart !== cart) this.encherCesta(v, cart);
    }
  }

  /** Mostra só as N primeiras embalagens de cada gôndola com SKU; mexe apenas nas instâncias alteradas. */
  setStock(estoque: Record<string, number>): void {
    for (const gv of this.gondolas) {
      const sku = gv.data.sku;
      if (!gv.pack || !sku) continue;
      const v = estoque[sku];
      if (v === undefined || !Number.isFinite(v)) continue;
      const n = clamp(Math.floor(v), 0, gv.base.length);
      if (n === gv.visible) continue;
      const de = Math.min(n, gv.visible);
      const ate = Math.max(n, gv.visible);
      for (let i = de; i < ate; i++) gv.pack.setMatrixAt(i, i < n ? gv.base[i] : ZERO);
      gv.pack.instanceMatrix.needsUpdate = true;
      gv.visible = n;
    }
  }

  /** Quantidade de embalagens visíveis na gôndola (diagnóstico). */
  getVisibleCount(id: string): number {
    return this.gondolas.find((g) => g.id === id)?.visible ?? 0;
  }

  /** Mostra 0..n caixas na cesta, n = soma do carrinho. */
  setCart(cart: Record<string, number>): void {
    const v = this.visitantes.get(ID_AVATAR);
    if (v) this.encherCesta(v, cart);
  }

  private encherCesta(v: Visitante, cart: Record<string, number>): void {
    v.cart = cart;
    const unidades: string[] = [];
    for (const [sku, qtd] of Object.entries(cart)) {
      for (let i = 0; i < Math.floor(qtd) && unidades.length < MAX_CAIXAS_CESTA; i++) unidades.push(sku);
    }
    v.partes.caixas.forEach((caixa, i) => {
      const sku = unidades[i];
      caixa.visible = sku !== undefined;
      if (sku !== undefined) caixa.material = this.materialSku.get(sku) ?? this.materialCaixaNeutra;
    });
  }

  setSelection(id: string | null): void {
    for (const gv of this.gondolas) {
      const ativo = gv.id === id;
      gv.outline.visible = ativo;
      for (const m of gv.frameMaterials) {
        m.emissive.setHex(ativo ? COR_LARANJA : 0x000000);
        m.emissiveIntensity = ativo ? 0.4 : 0;
      }
    }
    this.selecionado = id;
    for (const [vid, v] of this.visitantes) this.realcar(v, vid === id);
  }

  private realcar(v: Visitante, ativo: boolean): void {
    v.partes.anel.visible = ativo;
    for (const m of v.partes.materiais) {
      m.emissive.setHex(ativo ? COR_LARANJA : 0x000000);
      m.emissiveIntensity = ativo ? 0.35 : 0;
    }
  }

  setView(view: ViewMode): void {
    if (view === this.view) return;
    this.transicao = null;
    this.view = view;
    this.controls.enabled = view === 'orbita';
    this.topControls.enabled = view === 'superior';
  }

  /** Leva a câmera ao objeto selecionado ('A', 'B', 'M' ou 'V01'). */
  focusSelection(id: string | null): void {
    if (!id) return;
    const alvo = this.pontoDeFoco(id);
    if (!alvo) return;
    this.emCasa = false;
    if (this.view === 'orbita') {
      const desloc = this.persp.position.clone().sub(this.controls.target);
      desloc.setLength(clamp(this.visitantes.has(id) ? 6.5 : 9.5, this.controls.minDistance, this.controls.maxDistance));
      this.moverCamera(alvo.clone().add(desloc), alvo, this.persp.zoom);
    } else {
      this.moverCamera(new THREE.Vector3(alvo.x, ALTURA_TOP, alvo.z), alvo, 2);
    }
  }

  /** Volta à visão geral: perspectiva elevada olhando o centro (ou a planta inteira na vista superior). */
  resetView(): void {
    if (this.view === 'orbita') {
      this.emCasa = true;
      this.moverCamera(posicaoCasa(this.persp.aspect), ALVO_HOME, 1);
    } else {
      this.moverCamera(new THREE.Vector3(ALVO_HOME.x, ALTURA_TOP, ALVO_HOME.z), ALVO_HOME, 1);
    }
  }

  setReducedMotion(reduzido: boolean): void {
    this.reduced = reduzido;
    if (reduzido && this.transicao) this.finalizarTransicao();
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    cancelAnimationFrame(this.rafId);
    this.resizeObserver?.disconnect();
    this.resizeObserver = null;
    const dom = this.renderer.domElement;
    dom.removeEventListener('pointerdown', this.aoPressionar);
    dom.removeEventListener('pointerup', this.aoSoltar);
    this.controls.removeEventListener('start', this.aoInteragir);
    this.topControls.removeEventListener('start', this.aoInteragir);
    this.controls.dispose();
    this.topControls.dispose();

    this.scene.traverse((o) => {
      const m = o as THREE.Mesh;
      m.geometry?.dispose();
      const mat = m.material as THREE.Material | THREE.Material[] | undefined;
      if (Array.isArray(mat)) mat.forEach((x) => x.dispose());
      else mat?.dispose();
      if ((o as THREE.InstancedMesh).isInstancedMesh) (o as THREE.InstancedMesh).dispose();
    });
    this.materialSku.forEach((m) => m.dispose());
    this.materialCaixaNeutra.dispose();
    this.scene.clear();

    this.labelRenderer.domElement.remove();
    this.renderer.dispose();
    this.renderer.forceContextLoss();
    dom.remove();
  }

  // ───────────────────────── construção da cena ─────────────────────────

  private mat(cor: number, rugosidade = 0.7): THREE.MeshStandardMaterial {
    return new THREE.MeshStandardMaterial({ color: cor, roughness: rugosidade, metalness: 0.05 });
  }

  private caixa(
    lx: number,
    ly: number,
    lz: number,
    material: THREE.Material,
    pos: [number, number, number] = [0, 0, 0],
    sombra = true,
  ): THREE.Mesh {
    const m = new THREE.Mesh(new THREE.BoxGeometry(lx, ly, lz), material);
    m.position.set(...pos);
    m.castShadow = sombra;
    m.receiveShadow = true;
    return m;
  }

  private rotulo(texto: string, pos: THREE.Vector3, pai: THREE.Object3D = this.scene): CSS2DObject {
    const el = document.createElement('div');
    el.className = 'scene-label';
    el.textContent = texto;
    const obj = new CSS2DObject(el);
    obj.position.copy(pos);
    pai.add(obj);
    return obj;
  }

  private construirLuzes(): void {
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0xaab2bd, 1.4));
    const sol = new THREE.DirectionalLight(0xffffff, 2.2);
    sol.position.set(0, 16, 14);
    sol.target.position.copy(ALVO_HOME);
    sol.castShadow = true;
    sol.shadow.mapSize.set(1024, 1024);
    const c = sol.shadow.camera;
    c.left = -10;
    c.right = 10;
    c.top = 10;
    c.bottom = -10;
    c.near = 1;
    c.far = 45;
    sol.shadow.bias = -0.0005;
    sol.shadow.normalBias = 0.02;
    this.scene.add(sol, sol.target);
  }

  private construirPiso(): void {
    const { largura, profundidade } = this.store;
    const piso = new THREE.Mesh(new THREE.PlaneGeometry(largura, profundidade), this.mat(0xf3f4f6, 0.95));
    piso.rotation.x = -Math.PI / 2;
    piso.position.set(largura / 2, 0, profundidade / 2);
    piso.receiveShadow = true;
    naoSelecionavel(piso);
    this.scene.add(piso);
  }

  private construirParedes(): void {
    const { largura: W, profundidade: D, entrada, saida } = this.store;
    const material = this.mat(0xc4cad3, 0.9);
    const parede = (x0: number, z0: number, x1: number, z1: number): void => {
      if (Math.hypot(x1 - x0, z1 - z0) < 1e-6) return;
      const esp = 0.12;
      const horizontal = z0 === z1;
      const comp = horizontal ? Math.abs(x1 - x0) : Math.abs(z1 - z0);
      const m = horizontal
        ? this.caixa(comp, ALTURA_PAREDE, esp, material)
        : this.caixa(esp, ALTURA_PAREDE, comp, material);
      m.position.set((x0 + x1) / 2, ALTURA_PAREDE / 2, (z0 + z1) / 2);
      naoSelecionavel(m);
      this.scene.add(m);
    };
    parede(0, 0, W, 0);
    parede(0, 0, 0, D);
    parede(W, 0, W, D);
    // Parede da entrada/saída (z = D) com vãos de 1,5 m nas posições indicadas.
    const vaos = [entrada[0], saida[0]].sort((a, b) => a - b);
    let cursor = 0;
    for (const cx of vaos) {
      parede(cursor, D, cx - VAO_M / 2, D);
      cursor = cx + VAO_M / 2;
    }
    parede(cursor, D, W, D);
  }

  private construirMarcadores(): void {
    const marcador = (xz: [number, number], cor: number, texto: string): void => {
      const disco = new THREE.Mesh(
        new THREE.CircleGeometry(0.4, 32),
        new THREE.MeshStandardMaterial({ color: cor, roughness: 0.8 }),
      );
      disco.rotation.x = -Math.PI / 2;
      disco.position.set(xz[0], 0.012, xz[1]);
      disco.receiveShadow = true;
      naoSelecionavel(disco);
      this.scene.add(disco);
      // Tapete no vão da parede, para ler onde fica a porta.
      const tapete = this.caixa(VAO_M, 0.012, 0.5, this.mat(cor, 0.9), [xz[0], 0.006, this.store.profundidade - 0.25], false);
      naoSelecionavel(tapete);
      this.scene.add(tapete);
      this.rotulo(texto, new THREE.Vector3(xz[0], 0.9, xz[1] + 0.35));
    };
    marcador(this.store.entrada, 0x2fa36b, 'Entrada');
    marcador(this.store.saida, 0x3b82c4, 'Saída');
  }

  private materialDoSku(sku: string): THREE.MeshStandardMaterial {
    let m = this.materialSku.get(sku);
    if (!m) {
      m = this.mat(COR_SKU[sku] ?? COR_SKU_PADRAO, 0.8);
      this.materialSku.set(sku, m);
    }
    return m;
  }

  private construirGondola(g: Gondola): GondolaView {
    const w = g.largura;
    const d = g.profundidade;
    const H = ALTURA_GONDOLA;
    const group = new THREE.Group();
    group.position.set(g.centro[0], 0, g.centro[1]);
    group.userData.selId = g.id;

    const grafite = this.mat(COR_GRAFITE, 0.65);
    const laranja = this.mat(COR_LARANJA, 0.5);
    const frameMaterials = [grafite, laranja];

    group.add(this.caixa(w, 0.1, d, grafite, [0, 0.05, 0]));
    group.add(this.caixa(0.06, H, d, grafite, [0, H / 2, 0]));
    for (let i = 0; i < NIVEIS; i++) group.add(this.caixa(w, 0.03, d, grafite, [0, TOPO_NIVEL[i] - 0.015, 0]));
    for (const lado of [-1, 1]) group.add(this.caixa(w, H, 0.05, grafite, [0, H / 2, lado * (d / 2 - 0.025)]));
    group.add(this.caixa(w + 0.04, 0.05, d + 0.04, grafite, [0, H + 0.025, 0]));
    // Sinalização laranja: faixa no alto da face voltada ao corredor (-X).
    group.add(this.caixa(0.03, 0.16, d, laranja, [-w / 2 - 0.03, H - 0.08, 0], false));

    // Caixa de seleção invisível: torna a gôndola inteira clicável.
    const alvo = new THREE.Mesh(new THREE.BoxGeometry(w, H, d), new THREE.MeshBasicMaterial({ visible: false }));
    alvo.position.y = H / 2;
    group.add(alvo);

    // Contorno laranja (visível só quando selecionada).
    const caixaContorno = new THREE.BoxGeometry(w + 0.14, H + 0.14, d + 0.14);
    const outline = new THREE.LineSegments(
      new THREE.EdgesGeometry(caixaContorno),
      new THREE.LineBasicMaterial({ color: COR_LARANJA }),
    );
    caixaContorno.dispose();
    outline.position.y = H / 2 + 0.02;
    outline.visible = false;
    naoSelecionavel(outline);
    group.add(outline);

    // Embalagens na face voltada ao corredor (-X): uma instância por unidade inicial.
    const sku = g.sku;
    const total = sku && g.estoque ? Math.max(0, Math.floor(g.estoque)) : 0;
    const decorativas = !sku ? 16 : 0;
    const n = total || decorativas;
    let pack: THREE.InstancedMesh | null = null;
    const base: THREE.Matrix4[] = [];
    if (n > 0) {
      const material = sku ? this.materialDoSku(sku) : this.mat(0x8c929b, 0.85);
      pack = new THREE.InstancedMesh(new THREE.BoxGeometry(PACOTE.x, PACOTE.y, PACOTE.z), material, n);
      const porNivel = Math.ceil(n / NIVEIS);
      const passo = Math.min(0.5, (d - 0.3) / porNivel);
      for (let k = 0; k < n; k++) {
        const nivel = k % NIVEIS;
        const vaga = Math.floor(k / NIVEIS);
        const escalaY = sku ? 1 : 0.8 + 0.1 * ((k * 7) % 4); // caixas da mista variam em altura
        const m = new THREE.Matrix4().compose(
          new THREE.Vector3(
            -w / 2 + 0.04 + PACOTE.x / 2,
            TOPO_NIVEL[nivel] + (PACOTE.y * escalaY) / 2,
            (vaga - (porNivel - 1) / 2) * passo,
          ),
          new THREE.Quaternion(),
          new THREE.Vector3(1, escalaY, 1),
        );
        base.push(m);
        pack.setMatrixAt(k, m);
      }
      pack.instanceMatrix.needsUpdate = true;
      pack.castShadow = true;
      pack.receiveShadow = true;
      pack.frustumCulled = false;
      naoSelecionavel(pack);
      group.add(pack);
    }

    // Rótulo acima do fundo da gôndola, longe do corredor onde o cliente caminha.
    this.rotulo(rotuloGondola(g), new THREE.Vector3(0, H + 0.55, -(d / 2) - 0.25), group);

    this.scene.add(group);
    return { id: g.id, data: g, group, frameMaterials, outline, pack, base, visible: sku ? n : 0 };
  }

  private construirCamera(id: string, xyz: [number, number, number]): void {
    const [x, y, z] = xyz;
    const grupo = new THREE.Group();
    grupo.position.set(x, y, z);
    const escuro = this.mat(0x1b1d21, 0.5);
    grupo.add(this.caixa(0.24, 0.12, 0.16, escuro));
    const lente = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.05, 16), this.mat(COR_LARANJA, 0.3));
    lente.position.y = -0.085;
    grupo.add(lente);
    const haste = this.caixa(0.03, 4.2 - y, 0.03, escuro, [0, (4.2 - y) / 2 + 0.06, 0], false);
    grupo.add(haste);
    // Cone discreto do campo de visão simulado.
    const raio = y * Math.tan((35 * Math.PI) / 180);
    const cone = new THREE.Mesh(
      new THREE.ConeGeometry(raio, y, 24, 1, true),
      new THREE.MeshBasicMaterial({
        color: COR_LARANJA,
        transparent: true,
        opacity: 0.07,
        depthWrite: false,
        side: THREE.DoubleSide,
      }),
    );
    cone.position.y = -y / 2;
    naoSelecionavel(cone);
    grupo.add(cone);
    this.scene.add(grupo);
    // Ao lado do dispositivo (+X), para não cobrir o rótulo da gôndola abaixo.
    this.rotulo(`${id} • câmera`, new THREE.Vector3(x + 0.75, y, z + 1.2)).element.classList.add('scene-label-sec');
  }

  private criarVisitante(id: string, rotulo: string): Visitante {
    const n = id === ID_AVATAR ? 0 : Number(id.replace(/\D/g, '')) || 0;
    const partes = this.construirAvatar(id, rotulo, CAMISAS[n % CAMISAS.length]);
    const v: Visitante = { partes, pose: null, yawAtual: 0, yawIniciado: false, amplitudeAndar: 0, cart: null };
    this.visitantes.set(id, v);
    this.scene.add(partes.root);
    this.pickables.push(partes.root);
    if (this.selecionado === id) this.realcar(v, true);
    return v;
  }

  private removerVisitante(id: string): void {
    const root = this.visitantes.get(id)?.partes.root;
    if (!root) return;
    this.visitantes.delete(id);
    this.pickables.splice(this.pickables.indexOf(root), 1);
    this.scene.remove(root);
    const compartilhados = new Set<unknown>([...this.materialSku.values(), this.materialCaixaNeutra]);
    root.traverse((o) => {
      if (o instanceof CSS2DObject) o.element.remove();
      const m = o as THREE.Mesh;
      m.geometry?.dispose();
      const mat = m.material as THREE.Material | undefined;
      if (mat && !compartilhados.has(mat)) mat.dispose();
    });
  }

  private construirAvatar(id: string, rotulo: string, corCamisa: number): PartesAvatar {
    const pele = this.mat(0xe0b48f, 0.8);
    const camisa = this.mat(corCamisa, 0.8);
    const calca = this.mat(0x34495e, 0.8);
    const sapato = this.mat(0x1d1f23, 0.7);
    const materiais = [pele, camisa, calca, sapato];

    const root = new THREE.Group();
    root.userData.selId = id;
    const body = new THREE.Group();
    root.add(body);

    const membro = (
      mat: THREE.Material,
      lx: number,
      ly: number,
      lz: number,
      y: number,
      z = 0,
    ): THREE.Mesh => this.caixa(lx, ly, lz, mat, [0, y, z]);

    // Pernas: quadril em y=0,92; coxa 0,44 + canela 0,42 + pé 0,06 ⇒ solado em y=0.
    const perna = (lado: number): { coxa: THREE.Group; joelho: THREE.Group } => {
      const coxa = new THREE.Group();
      coxa.position.set(lado * 0.09, 0.92, 0);
      coxa.add(membro(calca, 0.12, 0.44, 0.13, -0.22));
      const joelho = new THREE.Group();
      joelho.position.y = -0.44;
      joelho.add(membro(calca, 0.1, 0.42, 0.11, -0.21));
      joelho.add(membro(sapato, 0.11, 0.06, 0.24, -0.45, 0.05));
      coxa.add(joelho);
      body.add(coxa);
      return { coxa, joelho };
    };
    const pe = perna(1);
    const pd = perna(-1);

    // Tronco + cabeça (pivô no quadril).
    const torso = new THREE.Group();
    torso.position.y = 0.92;
    torso.add(this.caixa(0.36, 0.56, 0.2, camisa, [0, 0.28, 0]));
    torso.add(this.caixa(0.07, 0.06, 0.07, pele, [0, 0.59, 0]));
    const cabeca = new THREE.Mesh(new THREE.SphereGeometry(0.11, 20, 14), pele);
    cabeca.position.y = 0.72;
    cabeca.castShadow = true;
    torso.add(cabeca);
    torso.add(this.caixa(0.06, 0.04, 0.05, this.mat(0x8c6a4e, 0.8), [0, 0.71, 0.11], false)); // nariz: marca a frente
    body.add(torso);

    // Braços: ombro como pivô; o esquerdo (+X) segura a cesta.
    const braco = (lado: number): { ombro: THREE.Group; cotovelo: THREE.Group } => {
      const ombro = new THREE.Group();
      ombro.position.set(lado * 0.23, 0.5, 0);
      ombro.add(membro(camisa, 0.09, 0.3, 0.09, -0.15));
      const cotovelo = new THREE.Group();
      cotovelo.position.y = -0.3;
      cotovelo.add(membro(pele, 0.08, 0.28, 0.08, -0.14));
      const mao = new THREE.Mesh(new THREE.SphereGeometry(0.045, 12, 10), pele);
      mao.position.y = -0.3;
      mao.castShadow = true;
      cotovelo.add(mao);
      ombro.add(cotovelo);
      torso.add(ombro);
      return { ombro, cotovelo };
    };
    const be = braco(1);
    const bd = braco(-1);

    // Cesta na mão esquerda: pivô nivelado (compensa a rotação do antebraço).
    const cestaPivo = new THREE.Group();
    cestaPivo.position.y = -0.3;
    const laranja = this.mat(COR_LARANJA, 0.6);
    cestaPivo.add(this.caixa(0.3, 0.02, 0.22, laranja, [0, -0.1, 0]));
    cestaPivo.add(this.caixa(0.3, 0.09, 0.015, laranja, [0, -0.055, 0.1075]));
    cestaPivo.add(this.caixa(0.3, 0.09, 0.015, laranja, [0, -0.055, -0.1075]));
    cestaPivo.add(this.caixa(0.015, 0.09, 0.22, laranja, [0.1425, -0.055, 0]));
    cestaPivo.add(this.caixa(0.015, 0.09, 0.22, laranja, [-0.1425, -0.055, 0]));
    const caixas: THREE.Mesh[] = [];
    for (let i = 0; i < MAX_CAIXAS_CESTA; i++) {
      const c = new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.07, 0.07), this.materialCaixaNeutra);
      c.position.set(-0.105 + (i % 4) * 0.07, -0.055, -0.045 + Math.floor(i / 4) * 0.09);
      c.castShadow = true;
      c.visible = false;
      caixas.push(c);
      cestaPivo.add(c);
    }
    be.cotovelo.add(cestaPivo);

    // Alvo de clique invisível e anel de seleção no piso.
    const alvo = new THREE.Mesh(new THREE.BoxGeometry(0.7, 1.8, 0.6), new THREE.MeshBasicMaterial({ visible: false }));
    alvo.position.y = 0.9;
    root.add(alvo);
    const anel = new THREE.Mesh(
      new THREE.RingGeometry(0.38, 0.46, 40),
      new THREE.MeshBasicMaterial({ color: COR_LARANJA, side: THREE.DoubleSide }),
    );
    anel.rotation.x = -Math.PI / 2;
    anel.position.y = 0.02;
    anel.visible = false;
    naoSelecionavel(anel);
    root.add(anel);

    this.rotulo(rotulo, new THREE.Vector3(0, 2.05, 0), root);

    return {
      root,
      body,
      torso,
      coxaE: pe.coxa,
      coxaD: pd.coxa,
      joelhoE: pe.joelho,
      joelhoD: pd.joelho,
      ombroE: be.ombro,
      ombroD: bd.ombro,
      cotoveloE: be.cotovelo,
      cotoveloD: bd.cotovelo,
      cestaPivo,
      caixas,
      anel,
      materiais,
    };
  }

  // ───────────────────────── avatar a cada quadro ─────────────────────────

  private aplicarAvatar(v: Visitante, dt: number): void {
    const p = v.pose;
    if (!p) return;
    const a = v.partes;

    a.root.position.set(p.x, 0, p.z);
    if (this.reduced || !v.yawIniciado) v.yawAtual = p.yaw;
    else v.yawAtual += difAngulo(v.yawAtual, p.yaw) * (1 - Math.exp(-14 * dt));
    v.yawIniciado = true;
    a.root.rotation.y = v.yawAtual;

    // Amplitude da passada: some suavemente quando o cliente para (a fase `stride` fica congelada).
    const alvoAmp = p.walking ? 1 : 0;
    v.amplitudeAndar += (alvoAmp - v.amplitudeAndar) * (this.reduced ? 1 : 1 - Math.exp(-12 * dt));
    const ang = 0.55 * v.amplitudeAndar * p.stride;

    a.coxaE.rotation.x = -ang;
    a.coxaD.rotation.x = ang;
    a.joelhoE.rotation.x = Math.max(0, -ang) * 1.1;
    a.joelhoD.rotation.x = Math.max(0, ang) * 1.1;
    a.body.position.y = -0.86 * (1 - Math.cos(ang)); // mantém os pés no piso

    // Braço esquerdo carrega a cesta (dobrado à frente); direito balança em oposição às pernas.
    a.ombroE.rotation.set(-0.5 + ang * 0.15, 0, 0);
    a.cotoveloE.rotation.set(-1.1, 0, 0);
    a.cestaPivo.rotation.set(1.6 - ang * 0.15, 0, 0);

    const balancoD = new THREE.Quaternion().setFromEuler(new THREE.Euler(-ang * 0.9, 0, 0));
    let torcao = 0;
    let inclinacao = 0;
    let alvoLocal: THREE.Vector3 | null = null;

    if (p.reach > 0.001 && p.reachTarget) {
      a.root.updateMatrixWorld(true);
      const alvoMundo = new THREE.Vector3(...p.reachTarget);
      const noRoot = a.root.worldToLocal(alvoMundo.clone());
      torcao = clamp(Math.atan2(noRoot.x, noRoot.z), -0.9, 0.9) * p.reach;
      inclinacao = -0.12 * p.reach;
      a.torso.rotation.set(inclinacao, torcao, 0);
      a.torso.updateWorldMatrix(true, false);
      alvoLocal = a.torso.worldToLocal(alvoMundo.clone());
    } else {
      a.torso.rotation.set(0, 0, 0);
    }

    if (alvoLocal) {
      const direcao = alvoLocal.sub(a.ombroD.position).normalize();
      const apontar = new THREE.Quaternion().setFromUnitVectors(BAIXO, direcao);
      a.ombroD.quaternion.copy(balancoD).slerp(apontar, p.reach);
      a.cotoveloD.rotation.set(-0.12 - 0.1 * (1 - p.reach), 0, 0);
    } else {
      a.ombroD.quaternion.copy(balancoD);
      a.cotoveloD.rotation.set(-0.2, 0, 0);
    }
  }

  // ───────────────────────── câmera ─────────────────────────

  private get camera(): THREE.Camera {
    return this.view === 'orbita' ? this.persp : this.ortho;
  }

  private get controlesAtivos(): OrbitControls {
    return this.view === 'orbita' ? this.controls : this.topControls;
  }

  private pontoDeFoco(id: string): THREE.Vector3 | null {
    const v = this.visitantes.get(id);
    if (v) {
      const [ex, ez] = this.store.entrada;
      return new THREE.Vector3(v.pose?.x ?? ex, 0.9, v.pose?.z ?? ez);
    }
    const gv = this.gondolas.find((g) => g.id === id);
    return gv ? new THREE.Vector3(gv.data.centro[0], 0.8, gv.data.centro[1]) : null;
  }

  private moverCamera(pos: THREE.Vector3, alvo: THREE.Vector3, zoom: number): void {
    const cam = this.camera;
    const t: Transicao = {
      t0: performance.now(),
      fromPos: cam.position.clone(),
      toPos: pos.clone(),
      fromTarget: this.controlesAtivos.target.clone(),
      toTarget: alvo.clone(),
      fromZoom: this.view === 'superior' ? this.ortho.zoom : 1,
      toZoom: zoom,
    };
    this.transicao = t;
    if (this.reduced) this.finalizarTransicao();
  }

  private aplicarTransicao(k: number): void {
    const t = this.transicao;
    if (!t) return;
    const e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
    const ctl = this.controlesAtivos;
    this.camera.position.lerpVectors(t.fromPos, t.toPos, e);
    ctl.target.lerpVectors(t.fromTarget, t.toTarget, e);
    if (this.view === 'superior') {
      this.ortho.zoom = t.fromZoom + (t.toZoom - t.fromZoom) * e;
      this.ortho.updateProjectionMatrix();
    }
    ctl.update();
  }

  private finalizarTransicao(): void {
    this.aplicarTransicao(1);
    this.transicao = null;
  }

  private ajustarOrtografica(aspecto: number): void {
    const meiaL = this.store.largura / 2 + 1;
    const meiaA = Math.max(this.store.profundidade / 2 + 1, meiaL / aspecto);
    this.ortho.left = -meiaA * aspecto;
    this.ortho.right = meiaA * aspecto;
    this.ortho.top = meiaA;
    this.ortho.bottom = -meiaA;
    this.ortho.updateProjectionMatrix();
  }

  private redimensionar(): void {
    if (this.disposed) return;
    const w = Math.max(1, this.container.clientWidth);
    const h = Math.max(1, this.container.clientHeight);
    this.renderer.setSize(w, h);
    this.labelRenderer.setSize(w, h);
    this.persp.aspect = w / h;
    this.persp.updateProjectionMatrix();
    this.ajustarOrtografica(w / h);
    if (this.emCasa && !this.transicao) {
      this.persp.position.copy(posicaoCasa(w / h));
      this.controls.target.copy(ALVO_HOME);
      this.controls.update();
    }
  }

  // ───────────────────────── eventos e laço ─────────────────────────

  private readonly aoInteragir = (): void => {
    this.transicao = null;
    this.emCasa = false;
  };

  private readonly aoPressionar = (e: PointerEvent): void => {
    if (e.button !== 0) return;
    this.pointerDown = { x: e.clientX, y: e.clientY };
  };

  private readonly aoSoltar = (e: PointerEvent): void => {
    if (e.button !== 0 || !this.pointerDown) return;
    const moveu = Math.hypot(e.clientX - this.pointerDown.x, e.clientY - this.pointerDown.y);
    this.pointerDown = null;
    if (moveu > 5) return; // arrasto de câmera, não clique
    const rect = this.renderer.domElement.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) return;
    const ndc = new THREE.Vector2(
      ((e.clientX - rect.left) / rect.width) * 2 - 1,
      -(((e.clientY - rect.top) / rect.height) * 2 - 1),
    );
    this.raycaster.setFromCamera(ndc, this.camera);
    for (const hit of this.raycaster.intersectObjects(this.pickables, true)) {
      for (let o: THREE.Object3D | null = hit.object; o; o = o.parent) {
        const id = o.userData.selId as string | undefined;
        if (id) {
          this.onSelect(id);
          return;
        }
      }
    }
    this.onSelect(null);
  };

  private readonly laco = (agora: number): void => {
    if (this.disposed) return;
    this.rafId = requestAnimationFrame(this.laco);
    const dt = Math.min(0.1, Math.max(0, (agora - this.ultimoTick) / 1000));
    this.ultimoTick = agora;

    if (this.transicao) {
      const k = clamp((performance.now() - this.transicao.t0) / DURACAO_TRANSICAO_MS, 0, 1);
      this.aplicarTransicao(k);
      if (k >= 1) this.transicao = null;
    } else {
      this.controlesAtivos.update();
    }
    for (const v of this.visitantes.values()) this.aplicarAvatar(v, dt);
    const cam = this.camera;
    this.renderer.render(this.scene, cam);
    this.labelRenderer.render(this.scene, cam);
  };
}
