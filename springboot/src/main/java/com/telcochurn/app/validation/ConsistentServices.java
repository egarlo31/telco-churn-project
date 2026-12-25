package com.telcochurn.app.validation;

import jakarta.validation.Constraint;
import jakarta.validation.Payload;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

/**
 * Add-on services must agree with the base service: "No phone service" and
 * "No internet service" are used if, and only if, that service is "No". The
 * training data never breaks this rule, so the model has not seen such rows.
 */
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Constraint(validatedBy = ConsistentServicesValidator.class)
public @interface ConsistentServices {

    String message() default "is inconsistent with the contracted services";

    Class<?>[] groups() default {};

    Class<? extends Payload>[] payload() default {};
}
