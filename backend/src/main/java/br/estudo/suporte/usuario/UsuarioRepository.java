package br.estudo.suporte.usuario;

import java.util.Optional;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

@Repository
public class UsuarioRepository {

    private final JdbcClient jdbc;

    public UsuarioRepository(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<Usuario> porToken(String token) {
        return jdbc.sql("SELECT id, nome, admin FROM app.usuario WHERE token = ?")
                .param(token).query(Usuario.class).optional();
    }

    public Optional<Usuario> porId(long id) {
        return jdbc.sql("SELECT id, nome, admin FROM app.usuario WHERE id = ?")
                .param(id).query(Usuario.class).optional();
    }
}
