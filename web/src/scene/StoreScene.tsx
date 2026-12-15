// Wrapper React do motor 3D: cria o SceneEngine uma vez por loja e propaga as props.
import { useEffect, useRef } from 'react';
import type { JSX } from 'react';
import type { Frame, Store } from '../replay/types';
import { SceneEngine, type VisitanteCena } from './engine';
import './scene.css';

export interface StoreSceneProps {
  store: Store;
  frames: readonly Frame[];
  t: number;
  estoque: Record<string, number>;
  cart: Record<string, number>;
  selection: string | null;
  onSelect(id: string | null): void;
  view: 'orbita' | 'superior';
  focusToken: number;
  resetToken: number;
  reducedMotion: boolean;
  onWebGLError(msg: string): void;
  /** Rótulo do avatar, fixado na criação da cena. */
  rotuloCliente?: string;
  /** Vários clientes no lugar do avatar único. Definir desde a criação da cena. */
  visitantes?: readonly VisitanteCena[];
}

export function StoreScene(props: StoreSceneProps): JSX.Element {
  const { store, frames, t, estoque, cart, selection, view, focusToken, resetToken, reducedMotion, rotuloCliente = 'V01', visitantes } = props;
  const containerRef = useRef<HTMLDivElement>(null);
  const engineRef = useRef<SceneEngine | null>(null);

  // Props mais recentes para callbacks e para a criação do motor, sem recriá-lo.
  const latest = useRef(props);
  useEffect(() => {
    latest.current = props;
  });
  const focusVisto = useRef(focusToken);
  const resetVisto = useRef(resetToken);

  // Criação/descarte (StrictMode monta duas vezes: cada montagem tem o seu motor).
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    let engine: SceneEngine;
    try {
      engine = new SceneEngine(container, store, {
        onSelect: (id) => latest.current.onSelect(id),
        rotuloAvatar: latest.current.rotuloCliente,
        multiplos: !!latest.current.visitantes,
      });
    } catch (e) {
      latest.current.onWebGLError(e instanceof Error ? e.message : String(e));
      return;
    }
    engineRef.current = engine;
    const p = latest.current;
    engine.setReducedMotion(p.reducedMotion);
    engine.setView(p.view);
    engine.setStock(p.estoque);
    engine.setCart(p.cart);
    engine.setSelection(p.selection);
    if (p.frames.length > 0) engine.update(p.frames, p.t);
    if (p.visitantes) engine.setVisitantes(p.visitantes, p.t);
    return () => {
      engine.dispose();
      if (engineRef.current === engine) engineRef.current = null;
    };
  }, [store]);

  useEffect(() => {
    engineRef.current?.setReducedMotion(reducedMotion);
  }, [reducedMotion]);

  useEffect(() => {
    engineRef.current?.setView(view);
  }, [view]);

  useEffect(() => {
    if (frames.length > 0) engineRef.current?.update(frames, t);
  }, [frames, t]);

  useEffect(() => {
    if (visitantes) engineRef.current?.setVisitantes(visitantes, t);
  }, [visitantes, t]);

  useEffect(() => {
    engineRef.current?.setStock(estoque);
  }, [estoque]);

  useEffect(() => {
    engineRef.current?.setCart(cart);
  }, [cart]);

  useEffect(() => {
    engineRef.current?.setSelection(selection);
  }, [selection]);

  useEffect(() => {
    if (focusToken === focusVisto.current) return;
    focusVisto.current = focusToken;
    engineRef.current?.focusSelection(latest.current.selection);
  }, [focusToken]);

  useEffect(() => {
    if (resetToken === resetVisto.current) return;
    resetVisto.current = resetToken;
    engineRef.current?.resetView();
  }, [resetToken]);

  const ids = store.gondolas.map((g) => g.id).join(', ');
  return (
    <div
      ref={containerRef}
      className="scene-canvas"
      role="img"
      aria-label={`Planta 3D da loja ${store.id} com gôndolas ${ids} e ${visitantes ? 'clientes simulados' : `o cliente ${rotuloCliente}`}`}
    />
  );
}
