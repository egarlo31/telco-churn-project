package com.telcochurn.app.service;

import com.telcochurn.app.dto.CustomerRequest;
import com.telcochurn.app.dto.CustomerResponse;
import com.telcochurn.app.entity.Customer;
import com.telcochurn.app.exception.DuplicateResourceException;
import com.telcochurn.app.exception.InvalidRequestException;
import com.telcochurn.app.exception.ResourceNotFoundException;
import com.telcochurn.app.mapper.CustomerMapper;
import com.telcochurn.app.repository.CustomerRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Transactional(readOnly = true)
public class CustomerService {

    private final CustomerRepository customerRepository;

    public CustomerService(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    @Transactional
    public CustomerResponse create(CustomerRequest request) {
        if (customerRepository.existsById(request.customerId())) {
            throw new DuplicateResourceException(
                    "Customer already exists: " + request.customerId()
            );
        }
        Customer saved = customerRepository.save(CustomerMapper.toEntity(request));
        return CustomerMapper.toResponse(saved);
    }

    public CustomerResponse get(String customerId) {
        return CustomerMapper.toResponse(getEntity(customerId));
    }

    public Page<CustomerResponse> list(Pageable pageable) {
        // SQL gives no order by default: rows could repeat or go missing between
        // pages. The unique ID as last criterion makes every sort stable.
        Pageable stable = pageable.isUnpaged() ? pageable : PageRequest.of(
                pageable.getPageNumber(),
                pageable.getPageSize(),
                pageable.getSort().and(Sort.by("customerId"))
        );
        return customerRepository.findAll(stable).map(CustomerMapper::toResponse);
    }

    @Transactional
    public CustomerResponse update(String customerId, CustomerRequest request) {
        if (!customerId.equals(request.customerId())) {
            throw new InvalidRequestException(
                    "Path customerId does not match the request body."
            );
        }
        Customer customer = getEntity(customerId);
        CustomerMapper.copy(request, customer);
        return CustomerMapper.toResponse(customer);
    }

    @Transactional
    public void delete(String customerId) {
        customerRepository.delete(getEntity(customerId));
    }

    /** Loads the entity or throws a 404-mapped exception. */
    public Customer getEntity(String customerId) {
        return customerRepository.findById(customerId)
                .orElseThrow(() -> new ResourceNotFoundException(
                        "Customer not found: " + customerId
                ));
    }
}
