package com.telcochurn.app.validation;

import com.telcochurn.app.dto.CustomerRequest;
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;

/** Reports each inconsistent add-on as an error on its own field. */
public class ConsistentServicesValidator
        implements ConstraintValidator<ConsistentServices, CustomerRequest> {

    private static final String NO_PHONE = "No phone service";
    private static final String NO_INTERNET = "No internet service";

    @Override
    public boolean isValid(CustomerRequest request, ConstraintValidatorContext context) {
        if (request == null) {
            return true;
        }
        context.disableDefaultConstraintViolation();

        String phone = request.phoneService();
        String internet = request.internetService();
        // Non-short-circuit "&" so that every inconsistent field is reported.
        return check(context, "phoneService", phone, "multipleLines", request.multipleLines(), NO_PHONE)
                & internet(context, internet, "onlineSecurity", request.onlineSecurity())
                & internet(context, internet, "onlineBackup", request.onlineBackup())
                & internet(context, internet, "deviceProtection", request.deviceProtection())
                & internet(context, internet, "techSupport", request.techSupport())
                & internet(context, internet, "streamingTv", request.streamingTv())
                & internet(context, internet, "streamingMovies", request.streamingMovies());
    }

    private static boolean internet(
            ConstraintValidatorContext context, String service, String field, String addOn
    ) {
        return check(context, "internetService", service, field, addOn, NO_INTERNET);
    }

    private static boolean check(
            ConstraintValidatorContext context,
            String serviceField,
            String service,
            String addOnField,
            String addOn,
            String absentValue
    ) {
        // Missing values are reported by @NotBlank on the field itself.
        if (service == null || addOn == null) {
            return true;
        }
        boolean serviceAbsent = "No".equals(service);
        if (serviceAbsent == absentValue.equals(addOn)) {
            return true;
        }
        String message = serviceAbsent
                ? "must be '" + absentValue + "' when " + serviceField + " is 'No'"
                : "cannot be '" + absentValue + "' when " + serviceField + " is contracted";
        context.buildConstraintViolationWithTemplate(message)
                .addPropertyNode(addOnField)
                .addConstraintViolation();
        return false;
    }
}
