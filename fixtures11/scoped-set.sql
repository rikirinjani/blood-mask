USE `synthetic`;
CREATE TABLE `t` (`id` int, `name` varchar(50) COLLATE utf8mb4_general_ci, `born` date, `phone` bigint, `note` varchar(200), `city` varchar(50)) ENGINE=InnoDB;
INSERT INTO `t` SET `id`=1,`name`='Alice Example',`born`='1990-05-17',`phone`=81234567890,`note`='born 1990-05-17 ok',`city`='Rosemont';
