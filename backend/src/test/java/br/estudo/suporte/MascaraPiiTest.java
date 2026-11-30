package br.estudo.suporte;

import static org.assertj.core.api.Assertions.assertThat;

import br.estudo.suporte.chat.MascaraPii;
import org.junit.jupiter.api.Test;

class MascaraPiiTest {

    @Test
    void mascaraCpfEmailETelefone() {
        String saida = MascaraPii.mascarar("Sou o João, CPF 123.456.789-09, joao@email.com, fone (85) 98888-7777");
        assertThat(saida)
                .doesNotContain("123.456.789-09", "joao@email.com", "98888-7777")
                .contains("[CPF]", "[EMAIL]", "[TELEFONE]");
    }

    @Test
    void naoAlteraTextoSemDadosPessoais() {
        assertThat(MascaraPii.mascarar("quero excluir o registro 101")).isEqualTo("quero excluir o registro 101");
    }
}
