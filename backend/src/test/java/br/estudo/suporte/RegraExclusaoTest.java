package br.estudo.suporte;

import static org.assertj.core.api.Assertions.assertThat;

import br.estudo.suporte.registro.RegistroService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.annotation.Transactional;

/** Testa a regra de negócio contra o Postgres real (docker compose up -d postgres). Cada teste sofre rollback. */
@SpringBootTest
@Transactional
class RegraExclusaoTest {

    static final long ANA_ADMIN = 1, BRUNO_COMUM = 2;

    @Autowired RegistroService service;

    @Test
    void usuarioComumNaoPodeExcluir() {
        var r = service.excluir(BRUNO_COMUM, 101, "teste");
        assertThat(r.permitido()).isFalse();
        assertThat(r.codigo()).isEqualTo("SEM_PERMISSAO");
        assertThat(service.buscar("101")).hasSize(1);   // continua lá
    }

    @Test
    void adminPodeExcluirEARepeticaoEhIdempotente() {
        assertThat(service.verificarExclusao(ANA_ADMIN, 101).permitido()).isTrue();
        assertThat(service.excluir(ANA_ADMIN, 101, "teste").codigo()).isEqualTo("EXCLUIDO");
        assertThat(service.buscar("101")).isEmpty();
        // retry (ex.: a LLM ou a rede repetiu a chamada) não vira erro
        assertThat(service.excluir(ANA_ADMIN, 101, "teste").codigo()).isEqualTo("EXCLUIDO");
    }

    @Test
    void registroInexistente() {
        assertThat(service.verificarExclusao(ANA_ADMIN, 999).codigo()).isEqualTo("NAO_ENCONTRADO");
    }
}
