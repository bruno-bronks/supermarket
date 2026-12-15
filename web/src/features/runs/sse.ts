export interface MensagemSse {
  event: string;
  data: string;
}

/** Monta mensagens SSE a partir de pedaços que podem cortar linhas e caracteres em qualquer ponto. */
export function criarLeitorSse() {
  const utf8 = new TextDecoder();
  let resto = '';
  return (pedaco: Uint8Array): MensagemSse[] => {
    resto += utf8.decode(pedaco, { stream: true });
    const blocos = resto.split('\n\n');
    resto = blocos.pop()!;
    return blocos.flatMap((bloco) => {
      const m: MensagemSse = { event: 'message', data: '' };
      for (const linha of bloco.split('\n')) {
        if (linha.startsWith('event: ')) m.event = linha.slice(7);
        else if (linha.startsWith('data: ')) m.data += linha.slice(6);
      }
      return m.data ? [m] : []; // comentários de atividade não viram mensagem
    });
  };
}
