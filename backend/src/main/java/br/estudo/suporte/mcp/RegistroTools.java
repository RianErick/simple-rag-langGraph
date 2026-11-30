package br.estudo.suporte.mcp;

import br.estudo.suporte.registro.Registro;
import br.estudo.suporte.registro.RegistroService;
import br.estudo.suporte.registro.ResultadoExclusao;
import java.util.List;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

/**
 * Tools expostas pelo servidor MCP. Cada método @Tool vira uma tool MCP
 * (nome, descrição e JSON Schema dos parâmetros gerados a partir da assinatura).
 *
 * usuarioId NÃO é preenchido pela LLM: o agente o injeta a partir do contexto
 * autenticado. O endpoint /mcp só aceita chamadas com o token de serviço do agente.
 */
@Component
public class RegistroTools {

    private final RegistroService service;

    public RegistroTools(RegistroService service) {
        this.service = service;
    }

    @Tool(name = "buscar_registros", description = "Busca registros pelo id ou por parte do nome. Use antes de excluir para descobrir o id.")
    public List<Registro> buscarRegistros(@ToolParam(description = "id numérico ou parte do nome") String termo) {
        return service.buscar(termo);
    }

    @Tool(name = "verificar_exclusao", description = "Verifica, sem alterar nada, se o usuário atual pode excluir o registro.")
    public ResultadoExclusao verificarExclusao(
            @ToolParam(description = "id do usuário autenticado (preenchido pelo sistema)") long usuarioId,
            @ToolParam(description = "id do registro") long registroId) {
        return service.verificarExclusao(usuarioId, registroId);
    }

    @Tool(name = "excluir_registro", description = "Exclui um registro. Ação sensível: exige aprovação humana antes.")
    public ResultadoExclusao excluirRegistro(
            @ToolParam(description = "id do usuário autenticado (preenchido pelo sistema)") long usuarioId,
            @ToolParam(description = "id do registro") long registroId) {
        return service.excluir(usuarioId, registroId, "agente");
    }
}
