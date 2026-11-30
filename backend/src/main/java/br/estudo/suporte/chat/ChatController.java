package br.estudo.suporte.chat;

import br.estudo.suporte.Autenticacao;
import br.estudo.suporte.registro.Registro;
import br.estudo.suporte.registro.RegistroService;
import br.estudo.suporte.usuario.Usuario;
import java.util.List;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api")
public class ChatController {

    private static final int MAX_CARACTERES = 2000;

    private final AgenteClient agente;
    private final RegistroService registros;

    public ChatController(AgenteClient agente, RegistroService registros) {
        this.agente = agente;
        this.registros = registros;
    }

    public record MensagemRequest(String conversaId, String mensagem) {}
    public record AprovacaoRequest(String conversaId, boolean aprovado) {}

    @GetMapping("/eu")
    public Usuario eu(@RequestAttribute(Autenticacao.USUARIO) Usuario usuario) {
        return usuario;
    }

    @GetMapping("/registros")
    public List<Registro> registros() {
        return registros.listar();
    }

    @PostMapping("/chat")
    public ResponseEntity<?> chat(@RequestAttribute(Autenticacao.USUARIO) Usuario usuario,
                                  @RequestBody MensagemRequest req) {
        if (req.mensagem() == null || req.mensagem().isBlank() || req.mensagem().length() > MAX_CARACTERES) {
            return ResponseEntity.badRequest().body(Map.of("erro", "mensagem vazia ou maior que " + MAX_CARACTERES));
        }
        String mensagem = MascaraPii.mascarar(req.mensagem());   // LGPD: antes de sair do backend
        return ResponseEntity.ok(agente.conversar(threadId(usuario, req.conversaId()), usuario.id(), mensagem));
    }

    @PostMapping("/chat/aprovacao")
    public Map<String, Object> aprovar(@RequestAttribute(Autenticacao.USUARIO) Usuario usuario,
                                       @RequestBody AprovacaoRequest req) {
        return agente.retomar(threadId(usuario, req.conversaId()), usuario.id(), req.aprovado());
    }

    /**
     * thread_id = memória da conversa no LangGraph. É montado AQUI com o id do usuário
     * autenticado: o cliente não consegue ler nem retomar a conversa de outra pessoa.
     */
    private static String threadId(Usuario usuario, String conversaId) {
        String c = conversaId == null ? "padrao" : conversaId.replaceAll("[^A-Za-z0-9-]", "");
        return "u" + usuario.id() + ":" + c;
    }
}
