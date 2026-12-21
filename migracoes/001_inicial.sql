-- Tabelas, isolamento por loja e permissões. Contrato em docs/twin/15-contrato-postgresql.md.
-- Executado pela conta retail_dono, em uma transação. Arquivo já aplicado não muda: crie o próximo número.
-- O texto dos eventos fica como text: reenvio e resumo comparam o conteúdo original (D52).

CREATE TABLE instalacao(modo text NOT NULL CHECK (modo IN ('laboratorio','piloto')));
CREATE UNIQUE INDEX instalacao_unica ON instalacao((true));

CREATE TABLE events(store text NOT NULL CHECK (store<>''), id text NOT NULL, session text NOT NULL, seq bigint NOT NULL,
    payload text NOT NULL, actor text NOT NULL, ts timestamptz NOT NULL DEFAULT clock_timestamp(), pessoa text,
    PRIMARY KEY(store,id), UNIQUE(store,session,seq));
CREATE TABLE catalogs(store text NOT NULL CHECK (store<>''), session text NOT NULL, prices text NOT NULL, PRIMARY KEY(store,session));

-- rowid: mesma ordem de criação que o SQLite já oferece com esse nome.
CREATE TABLE runs(store text NOT NULL CHECK (store<>''), run_id text NOT NULL, client_id text NOT NULL, corpo text NOT NULL,
    planta text NOT NULL, inicial text NOT NULL, situacao text NOT NULL DEFAULT 'aberta', ts timestamptz NOT NULL DEFAULT clock_timestamp(),
    rowid bigint GENERATED ALWAYS AS IDENTITY, PRIMARY KEY(store,run_id), UNIQUE(store,client_id));
CREATE TABLE run_records(store text NOT NULL, run_id text NOT NULL, cursor bigint NOT NULL, event_id text NOT NULL, payload text NOT NULL,
    quadro text NOT NULL, precos text NOT NULL, actor text NOT NULL, ts timestamptz NOT NULL DEFAULT clock_timestamp(),
    tipo text NOT NULL DEFAULT 'evento', justificativa text, pessoa text,
    PRIMARY KEY(store,run_id,cursor), UNIQUE(store,run_id,event_id), FOREIGN KEY(store,run_id) REFERENCES runs);

CREATE TABLE assistant_log(id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, store text NOT NULL CHECK (store<>''), perfil text NOT NULL,
    situacao text NOT NULL, classe text, leituras text NOT NULL, regra text NOT NULL, duracao_ms bigint NOT NULL,
    gasto_centavos bigint NOT NULL, ts timestamptz NOT NULL DEFAULT clock_timestamp(), pessoa text);
CREATE INDEX assistant_log_loja ON assistant_log(store,id);

-- Nome, e-mail e identificação no provedor ficam só em pessoas: apagar a linha não altera o histórico.
CREATE TABLE pessoas(id text PRIMARY KEY, emissor text NOT NULL, sub text NOT NULL, nome text NOT NULL, email text NOT NULL,
    vista bigint NOT NULL, UNIQUE(emissor,sub));
CREATE TABLE vinculos(id text PRIMARY KEY, pessoa text NOT NULL, loja text NOT NULL CHECK (loja<>''), papel text NOT NULL, area text,
    criado bigint NOT NULL, criado_por text NOT NULL, retirado bigint, retirado_por text);
CREATE UNIQUE INDEX vinculo_ativo ON vinculos(pessoa,loja,papel,COALESCE(area,'')) WHERE retirado IS NULL;
CREATE INDEX vinculos_loja ON vinculos(loja);
CREATE TABLE sessoes(hash text PRIMARY KEY, pessoa text NOT NULL, vinculo text, criada bigint NOT NULL, usada bigint NOT NULL);
CREATE TABLE logins(estado text PRIMARY KEY, navegador text NOT NULL, nonce text NOT NULL, verificador text NOT NULL, criado bigint NOT NULL);

CREATE TABLE aprovacoes(n bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, loja text NOT NULL CHECK (loja<>''), id text NOT NULL,
    escopo text NOT NULL, area text NOT NULL, decisao text NOT NULL, pessoa text NOT NULL, em bigint NOT NULL, vence bigint NOT NULL,
    documento text NOT NULL, regra text NOT NULL, justificativa text NOT NULL, corpo text NOT NULL, teste boolean NOT NULL, UNIQUE(loja,id));
CREATE INDEX aprovacoes_atual ON aprovacoes(loja,escopo,area,n);
-- Vale também para a conta dona, que não passa pelas permissões abaixo.
CREATE FUNCTION aprovacao_fixa() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Aprovação não pode ser alterada'; END $$;
CREATE TRIGGER aprovacoes_fixas BEFORE UPDATE OR DELETE OR TRUNCATE ON aprovacoes FOR EACH STATEMENT EXECUTE FUNCTION aprovacao_fixa();

-- Loja e pessoa da transação. Sem elas, a comparação falha e nenhuma linha aparece (D48).
CREATE FUNCTION loja_atual() RETURNS text LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('retail.loja',true),'') $$;
CREATE FUNCTION pessoa_atual() RETURNS text LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('retail.pessoa',true),'') $$;

DO $$ DECLARE t text; BEGIN
    FOREACH t IN ARRAY ARRAY['events','catalogs','runs','run_records','assistant_log','aprovacoes','vinculos','pessoas'] LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
        EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
    END LOOP;
    FOREACH t IN ARRAY ARRAY['events','catalogs','runs','run_records','assistant_log'] LOOP
        EXECUTE format('CREATE POLICY loja ON %I TO retail_api USING (store=(SELECT loja_atual())) WITH CHECK (store=(SELECT loja_atual()))',t);
    END LOOP;
END $$;
CREATE POLICY loja ON aprovacoes TO retail_api USING (loja=(SELECT loja_atual())) WITH CHECK (loja=(SELECT loja_atual()));
CREATE POLICY ler ON vinculos FOR SELECT TO retail_api USING (loja=(SELECT loja_atual()) OR pessoa=(SELECT pessoa_atual()));
CREATE POLICY criar ON vinculos FOR INSERT TO retail_api WITH CHECK (loja=(SELECT loja_atual()));
CREATE POLICY retirar ON vinculos FOR UPDATE TO retail_api USING (loja=(SELECT loja_atual())) WITH CHECK (loja=(SELECT loja_atual()));
CREATE POLICY maquina ON vinculos TO retail_dono USING (true) WITH CHECK (true);
CREATE POLICY interno ON vinculos FOR SELECT TO retail_interno USING (true);

-- Perguntas que precisam olhar além da loja. Nenhuma diz de que loja é alguém.
CREATE FUNCTION sem_vinculo(quem text) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public,pg_temp
    AS $$ SELECT NOT EXISTS (SELECT FROM vinculos WHERE pessoa=quem AND retirado IS NULL) $$;
CREATE FUNCTION pessoa_existe(quem text) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public,pg_temp
    AS $$ SELECT EXISTS (SELECT FROM pessoas WHERE id=quem) $$;
CREATE FUNCTION pessoa_de(o_emissor text,o_sub text) RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public,pg_temp
    AS $$ SELECT id FROM pessoas WHERE emissor=o_emissor AND sub=o_sub $$;
CREATE FUNCTION apagar_pendentes(antes_de bigint) RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,public,pg_temp
    AS $$ DELETE FROM pessoas p WHERE vista<antes_de AND NOT EXISTS (SELECT FROM vinculos WHERE pessoa=p.id)
          AND NOT EXISTS (SELECT FROM sessoes WHERE pessoa=p.id) $$;

CREATE POLICY ler ON pessoas FOR SELECT TO retail_api USING (id=(SELECT pessoa_atual())
    OR EXISTS (SELECT FROM vinculos v WHERE v.pessoa=pessoas.id AND v.loja=(SELECT loja_atual())) OR sem_vinculo(id));
CREATE POLICY entrar ON pessoas FOR INSERT TO retail_api WITH CHECK (id=(SELECT pessoa_atual()));
CREATE POLICY atualizar ON pessoas FOR UPDATE TO retail_api USING (id=(SELECT pessoa_atual())) WITH CHECK (id=(SELECT pessoa_atual()));
CREATE POLICY maquina ON pessoas TO retail_dono USING (true) WITH CHECK (true);
CREATE POLICY interno ON pessoas TO retail_interno USING (true);

-- Eventos, registros, auditoria e aprovações: a API inclui e lê, nunca altera nem apaga (D49).
GRANT SELECT ON instalacao,migracoes TO retail_api;
GRANT SELECT,INSERT ON events,catalogs,runs,run_records,assistant_log,aprovacoes TO retail_api;
GRANT UPDATE(situacao) ON runs TO retail_api;
GRANT SELECT,INSERT,UPDATE(retirado,retirado_por) ON vinculos TO retail_api;
GRANT SELECT,INSERT,UPDATE(nome,email,vista) ON pessoas TO retail_api;
GRANT SELECT,INSERT,DELETE,UPDATE(usada,vinculo) ON sessoes TO retail_api;
GRANT SELECT,INSERT,DELETE ON logins TO retail_api;
GRANT SELECT ON vinculos,sessoes TO retail_interno;
GRANT SELECT,DELETE ON pessoas TO retail_interno;

GRANT CREATE ON SCHEMA public TO retail_interno;
ALTER FUNCTION sem_vinculo(text) OWNER TO retail_interno;
ALTER FUNCTION pessoa_existe(text) OWNER TO retail_interno;
ALTER FUNCTION pessoa_de(text,text) OWNER TO retail_interno;
ALTER FUNCTION apagar_pendentes(bigint) OWNER TO retail_interno;
REVOKE CREATE ON SCHEMA public FROM retail_interno;
-- Só depois da entrega: trocar o dono leva junto a permissão que ele tinha.
SET LOCAL ROLE retail_interno;
REVOKE EXECUTE ON FUNCTION sem_vinculo(text),pessoa_existe(text),pessoa_de(text,text),apagar_pendentes(bigint) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION sem_vinculo(text),pessoa_existe(text),pessoa_de(text,text),apagar_pendentes(bigint) TO retail_api,retail_dono;
RESET ROLE;
