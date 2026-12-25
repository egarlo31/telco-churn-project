package com.telcochurn.app.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.telcochurn.app.dto.CustomerRequest;
import com.telcochurn.app.dto.CustomerResponse;
import com.telcochurn.app.entity.Customer;
import com.telcochurn.app.exception.DuplicateResourceException;
import com.telcochurn.app.exception.InvalidRequestException;
import com.telcochurn.app.exception.ResourceNotFoundException;
import com.telcochurn.app.repository.CustomerRepository;
import com.telcochurn.app.support.TestCustomers;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

@ExtendWith(MockitoExtension.class)
class CustomerServiceTest {

    @Mock
    private CustomerRepository customerRepository;

    @InjectMocks
    private CustomerService customerService;

    @Test
    void createPersistsNewCustomer() {
        CustomerRequest request = TestCustomers.validRequest();
        when(customerRepository.existsById(TestCustomers.CUSTOMER_ID)).thenReturn(false);
        when(customerRepository.save(any(Customer.class))).thenAnswer(invocation -> invocation.getArgument(0));

        CustomerResponse response = customerService.create(request);

        assertThat(response.customerId()).isEqualTo(TestCustomers.CUSTOMER_ID);
        assertThat(response.internetService()).isEqualTo("Fiber optic");
        verify(customerRepository).save(any(Customer.class));
    }

    @Test
    void createRejectsDuplicates() {
        when(customerRepository.existsById(TestCustomers.CUSTOMER_ID)).thenReturn(true);

        assertThatThrownBy(() -> customerService.create(TestCustomers.validRequest()))
                .isInstanceOf(DuplicateResourceException.class);
        verify(customerRepository, never()).save(any());
    }

    @Test
    void getThrowsWhenMissing() {
        when(customerRepository.findById("MISSING")).thenReturn(Optional.empty());

        assertThatThrownBy(() -> customerService.get("MISSING"))
                .isInstanceOf(ResourceNotFoundException.class);
    }

    @Test
    void updateRejectsMismatchedPathAndBody() {
        CustomerRequest request = TestCustomers.validRequest();

        assertThatThrownBy(() -> customerService.update("OTHER-ID", request))
                .isInstanceOf(InvalidRequestException.class);
    }

    @Test
    void updateMutatesManagedEntity() {
        Customer customer = TestCustomers.validCustomer();
        when(customerRepository.findById(TestCustomers.CUSTOMER_ID)).thenReturn(Optional.of(customer));

        CustomerRequest update = new CustomerRequest(
                TestCustomers.CUSTOMER_ID,
                "Female",
                (short) 1,
                "No",
                "Yes",
                "No",
                "No phone service",
                "DSL",
                "No",
                "No",
                "No",
                "No",
                "No",
                "No",
                "One year",
                "No",
                "Mailed check",
                24,
                new java.math.BigDecimal("45.10"),
                new java.math.BigDecimal("1080.00"),
                "Yes"
        );

        CustomerResponse response = customerService.update(TestCustomers.CUSTOMER_ID, update);

        assertThat(response.gender()).isEqualTo("Female");
        assertThat(response.contract()).isEqualTo("One year");
        assertThat(response.churn()).isEqualTo("Yes");
        assertThat(customer.getTenure()).isEqualTo(24);
    }

    @Test
    void deleteThrowsWhenMissing() {
        when(customerRepository.findById("MISSING")).thenReturn(Optional.empty());

        assertThatThrownBy(() -> customerService.delete("MISSING"))
                .isInstanceOf(ResourceNotFoundException.class);
    }

    @Test
    void listAlwaysUsesTheIdAsLastSortCriterion() {
        when(customerRepository.findAll(any(Pageable.class))).thenReturn(Page.empty());

        customerService.list(PageRequest.of(2, 10, Sort.by("tenure").descending()));

        verify(customerRepository).findAll(PageRequest.of(
                2, 10, Sort.by("tenure").descending().and(Sort.by("customerId"))));
    }
}
