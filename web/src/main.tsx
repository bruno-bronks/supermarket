import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import { loadReplay } from './data';
import './styles.css';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App data={loadReplay()} />
  </StrictMode>,
);
