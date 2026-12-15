import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { Root } from './Root';
import { loadReplay } from './data';
import './styles.css';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Root data={loadReplay()} />
  </StrictMode>,
);
