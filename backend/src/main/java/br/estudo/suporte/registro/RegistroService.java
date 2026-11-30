package br.estudo.suporte.registro;

import br.estudo.suporte.usuario.Usuario;
import br.estudo.suporte.usuario.UsuarioRepository;
import java.util.List;
import java.util.Optional;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Regra de negócio e AUTORIDADE FINAL sobre a exclusão.
 * A mesma regra está descrita na base de conhecimento (para a LLM explicar),
 * mas quem faz cumprir é este código — a LLM nunca decide se pode.
 */
@Service
public class RegistroService {

    private final JdbcClient jdbc;
    private final UsuarioRepository usuarios;

    public RegistroService(JdbcClient jdbc, UsuarioRepository usuarios) {
        this.jdbc = jdbc;
        this.usuarios = usuarios;
    }

    public List<Registro> listar() {
        return jdbc.sql("SELECT id, nome, descricao FROM app.registro ORDER BY id").query(Registro.class).list();
    }

    /** Busca por id exato ou por parte do nome (sem diferenciar maiúsculas). */
    public List<Registro> buscar(String termo) {
        String t = termo == null ? "" : termo.trim();
        if (t.matches("\\d+")) {
            return jdbc.sql("SELECT id, nome, descricao FROM app.registro WHERE id = ?")
                    .param(Long.parseLong(t)).query(Registro.class).list();
        }
        return jdbc.sql("SELECT id, nome, descricao FROM app.registro WHERE nome ILIKE ? ORDER BY id LIMIT 5")
                .param("%" + t + "%").query(Registro.class).list();
    }

    /** Só leitura: diz se a exclusão seria permitida. Evita pedir aprovação humana para algo que será negado. */
    public ResultadoExclusao verificarExclusao(long usuarioId, long registroId) {
        Optional<Usuario> usuario = usuarios.porId(usuarioId);
        if (usuario.isEmpty()) {
            return ResultadoExclusao.negado("USUARIO_INVALIDO", "Usuário não identificado.");
        }
        if (!usuario.get().admin()) {
            return ResultadoExclusao.negado("SEM_PERMISSAO", "Somente administradores podem excluir registros.");
        }
        if (porId(registroId).isEmpty()) {
            return ResultadoExclusao.negado("NAO_ENCONTRADO", "Registro " + registroId + " não existe.");
        }
        return ResultadoExclusao.permitido("Exclusão permitida para " + usuario.get().nome() + ".");
    }

    /**
     * Executa a exclusão. Valida a regra DE NOVO (o estado pode ter mudado entre
     * a verificação e a aprovação humana) e é idempotente: repetir a chamada não dá erro.
     */
    @Transactional
    public ResultadoExclusao excluir(long usuarioId, long registroId, String origem) {
        ResultadoExclusao verificacao = verificarExclusao(usuarioId, registroId);
        if (!verificacao.permitido()) {
            boolean jaExcluido = "NAO_ENCONTRADO".equals(verificacao.codigo()) && jaFoiExcluido(registroId);
            ResultadoExclusao r = jaExcluido
                    ? ResultadoExclusao.excluido("Registro " + registroId + " já havia sido excluído.")
                    : verificacao;
            auditar(usuarioId, registroId, r.codigo(), origem);
            return r;
        }
        jdbc.sql("DELETE FROM app.registro WHERE id = ?").param(registroId).update();
        auditar(usuarioId, registroId, "EXCLUIDO", origem);
        return ResultadoExclusao.excluido("Registro " + registroId + " excluído.");
    }

    private Optional<Registro> porId(long id) {
        return jdbc.sql("SELECT id, nome, descricao FROM app.registro WHERE id = ?")
                .param(id).query(Registro.class).optional();
    }

    private boolean jaFoiExcluido(long registroId) {
        return jdbc.sql("SELECT count(*) FROM app.auditoria WHERE registro_id = ? AND resultado = 'EXCLUIDO'")
                .param(registroId).query(Long.class).single() > 0;
    }

    private void auditar(long usuarioId, long registroId, String resultado, String origem) {
        jdbc.sql("INSERT INTO app.auditoria (usuario_id, acao, registro_id, resultado, origem) VALUES (?, 'EXCLUIR', ?, ?, ?)")
                .params(usuarioId, registroId, resultado, origem).update();
    }
}
