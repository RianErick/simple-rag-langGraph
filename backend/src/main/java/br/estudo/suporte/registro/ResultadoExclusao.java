package br.estudo.suporte.registro;

/**
 * Resultado estruturado (em vez de exceção): a LLM recebe um código estável
 * e consegue explicar ao usuário o que aconteceu, sem precisar interpretar stack trace.
 */
public record ResultadoExclusao(boolean permitido, String codigo, String mensagem) {

    public static ResultadoExclusao permitido(String msg) { return new ResultadoExclusao(true, "PERMITIDO", msg); }
    public static ResultadoExclusao excluido(String msg)  { return new ResultadoExclusao(true, "EXCLUIDO", msg); }
    public static ResultadoExclusao negado(String codigo, String msg) { return new ResultadoExclusao(false, codigo, msg); }
}
