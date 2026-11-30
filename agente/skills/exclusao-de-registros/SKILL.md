---
name: exclusao-de-registros
description: Procedimento passo a passo para atender um pedido de exclusão de registro.
---
# Procedimento: exclusão de registro

1. Identifique o registro. Se o usuário deu um nome, use `buscar_registros` para obter o id.
   - Se houver mais de um resultado, liste-os e pergunte qual deles. Não escolha sozinho.
   - Se não houver resultado, informe e encerre.
2. Chame `verificar_exclusao` com o id.
   - Se `permitido` for false, explique o motivo ao usuário usando o campo `mensagem`
     e, se for SEM_PERMISSAO, oriente a pedir a um administrador. Não tente de novo.
3. Se for permitido, chame `excluir_registro`. O sistema pedirá confirmação ao usuário.
4. Depois do resultado, informe em uma frase o que aconteceu, com o id e o nome do registro.

Nunca afirme que um registro foi excluído sem o resultado `EXCLUIDO` vindo da ferramenta.
