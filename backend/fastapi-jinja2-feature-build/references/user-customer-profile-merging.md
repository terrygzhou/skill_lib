# User→Customer Profile Merging

## Architecture

The `users` table stores authentication-only fields: `id`, `email`, `password_hash`, `role`, `is_active`, `customer_id`.

The `customers` table stores profile/address fields: `first_name`, `last_name`, `phone`, `address_line1/2`, `city`, `state`, `postcode`, `country`, `date_of_birth`, `sex`.

A `users.customer_id` FK links them. New users are auto-enrolled with a linked `Customer` record during registration.

## UserProfile Schema

The `UserProfile` Pydantic schema extends `User` base fields with all `Customer` fields:

```python
class UserProfile(BaseModel):
    # From User
    id: uuid.UUID
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime

    # Merged from Customer
    first_name: str | None = None
    last_name: str | None = None
    full_name: str | None = None  # computed: f"{first} {last}"
    phone: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    postcode: str | None = None
    country: str | None = None
    date_of_birth: datetime | None = None
    sex: str | None = None

    model_config = {"from_attributes": True}
```

## Runtime Merge (in get_user_profile)

```python
async def get_user_profile(user_id: str, db: AsyncSession) -> UserProfile:
    user = await db.get(User, uuid.UUID(user_id))
    profile = UserProfile.model_validate(user)

    if user.customer_id:
        cust = await db.get(Customer, user.customer_id)
        if cust:
            profile.first_name = cust.first_name
            profile.last_name = cust.last_name
            profile.full_name = f"{cust.first_name} {cust.last_name}"
            profile.phone = cust.phone or profile.phone
            profile.address_line1 = cust.address_line1
            # ... remaining fields
    return profile
```

## Migration Pattern (removing columns from User)

1. Migrate existing data: `UPDATE customers SET first_name = ... FROM users WHERE ...`
2. Drop columns: `ALTER TABLE users DROP COLUMN full_name, ...`
3. Update model: remove column definitions from `User` model
4. Update services: change `user.full_name = ...` → `user.customer.first_name = ...`
5. Rebuild container

## Registration (auto-create Customer)

```python
async def register_user(email, phone, password, db):
    user = User(email=email, phone=phone, password_hash=hash_password(password), role="user")
    db.add(user)
    await db.flush()

    customer = Customer(email=email, phone=phone)
    db.add(customer)
    await db.commit()
    await db.refresh(customer)

    user.customer_id = customer.id
    await db.commit()
    await db.refresh(user)
    return user
```

## Email-Based Customer Update (e.g. membership_service)

When a service receives customer profile data keyed by email (not user_id), find the User first, then update the linked Customer:

```python
async def update_profile(customer_data: dict, db: AsyncSession):
    from sqlalchemy import select as sa_select
    from app.models import Customer

    stmt = sa_select(User).where(User.email == customer_data["email"])
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if user:
        if user.customer_id:
            cust = await db.get(Customer, user.customer_id)
            if cust:
                cust.first_name = customer_data.get("first_name")
                cust.last_name = customer_data.get("last_name")
                # ... update other fields
        else:
            cust = Customer(first_name=customer_data.get("first_name"), ...)
            db.add(cust)
            await db.flush()
            user.customer_id = cust.id
    else:
        raise HTTPException(status_code=404, detail="User not found")
    
    await db.commit()
```

**Pitfall:** Never try to set `user.first_name` or `user.address_line1` — those columns no longer exist. All profile data must go through `user.customer`.

## Separate Admin App Pattern

When building a separate admin application (e.g. `adminApp` on a different port):

- **Same database, separate app** — admin app reads from `gloryev_uat` but runs independently
- **Own authentication** — admin login endpoint, separate from customer auth
- **Read-heavy** — admin is primarily view/query, not mutation
- **Feature spec** — give it its own numbered feature directory under `specs/`
- **Docker** — either a separate service in `docker-compose.yml` or same API with `/admin/` prefix
