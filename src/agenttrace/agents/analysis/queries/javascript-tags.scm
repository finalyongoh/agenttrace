(function_declaration
  name: (identifier) @name.definition.function)

(function_expression
  name: (identifier) @name.definition.function)

(variable_declarator
  name: (identifier) @name.definition.function
  value: (arrow_function))

(class_declaration
  name: (identifier) @name.definition.class)

(method_definition
  name: (property_identifier) @name.definition.method)

(variable_declarator
  name: (identifier) @name.definition.const)

(call_expression
  function: [
    (identifier) @name.reference.call
    (member_expression
      property: (property_identifier) @name.reference.call)
  ])

(new_expression
  constructor: (identifier) @name.reference.class)
