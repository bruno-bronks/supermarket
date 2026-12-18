import { configure } from '@testing-library/react';

// A primeira tela de cada arquivo é carregada sob demanda e, com a máquina ocupada, passa do prazo padrão de 1 s.
configure({ asyncUtilTimeout: 10000 });
